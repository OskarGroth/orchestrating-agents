#!/usr/bin/env python3
"""Claude Code SessionStart hook: prevent git-skew rule rot (Auto-FF + warn).

Runs at session start inside any git repository:
1. Fetches origin's default branch with a short timeout (offline/slow safe).
2. If on the default branch (`main` / `master`), 0 commits ahead, 0 staged
   changes, and no active `.git/index.lock`, attempts `git merge --ff-only`.
   - Leaves unrelated dirty files (e.g. Xcode `.xcscheme` edits) and untracked
     files untouched; git only refuses if an incoming commit touches the exact
     same dirty file, in which case git aborts atomically with zero disk writes.
   - If rule files (`AGENTS.md`, `CLAUDE.md`, `.claude/`, policy docs) changed
     in the fast-forwarded commits, injects an `additionalContext` note telling
     Claude to re-read them immediately.
3. If fast-forward did not happen (file overlap, staged changes, feature branch,
   or diverged local branch) and `origin/<default>` moved ahead on rule files,
   injects a concise warning into Claude's turn-1 context.
4. Always exits 0 so it never breaks or blocks starting a session.
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

FETCH_TIMEOUT_SEC = 4
CMD_TIMEOUT_SEC = 5

RULE_EXACT = {
    "AGENTS.md",
    "CLAUDE.md",
    "MARKETING-POLICY.md",
}
RULE_PREFIXES = (
    ".claude/",
    "docs/DEVELOPMENT.md",
    "docs/ORCHESTRATION.md",
    "docs/TESTING.md",
    "docs/RELEASE.md",
)


def run_git(cwd: str, args: list[str], timeout: int = CMD_TIMEOUT_SEC) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(
            ["git", *args],
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def is_rule_file(path: str) -> bool:
    if path in RULE_EXACT:
        return True
    return any(path == p or path.startswith(p) for p in RULE_PREFIXES)


def emit(message: str) -> None:
    if not message:
        return
    payload = {
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": message,
        }
    }
    sys.stdout.write(json.dumps(payload) + "\n")


def detect_default_branch(cwd: str) -> tuple[str, str] | None:
    """Return (branch_name, remote_ref) e.g. ('main', 'origin/main')."""
    sym = run_git(cwd, ["symbolic-ref", "--quiet", "refs/remotes/origin/HEAD"])
    if sym and sym.returncode == 0:
        ref = sym.stdout.strip()
        prefix = "refs/remotes/origin/"
        if ref.startswith(prefix):
            name = ref[len(prefix) :]
            return name, f"origin/{name}"
    for candidate in ("main", "master"):
        chk = run_git(cwd, ["rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{candidate}"])
        if chk and chk.returncode == 0:
            return candidate, f"origin/{candidate}"
    return None


def changed_rule_files(cwd: str, base_rev: str, target_rev: str) -> list[str]:
    diff = run_git(cwd, ["diff", "--name-only", f"{base_rev}..{target_rev}"])
    if not diff or diff.returncode != 0:
        return []
    return [line.strip() for line in diff.stdout.splitlines() if line.strip() and is_rule_file(line.strip())]


def main() -> int:
    # Claude Code passes hook payload JSON on stdin (including cwd); fall back to os.getcwd().
    cwd = os.getcwd()
    try:
        if not sys.stdin.isatty():
            raw = sys.stdin.read().strip()
            if raw:
                data = json.loads(raw)
                if isinstance(data, dict) and isinstance(data.get("cwd"), str) and os.path.isdir(data["cwd"]):
                    cwd = data["cwd"]
    except Exception:
        pass

    inside = run_git(cwd, ["rev-parse", "--is-inside-work-tree"])
    if not inside or inside.returncode != 0 or inside.stdout.strip() != "true":
        return 0

    git_dir_res = run_git(cwd, ["rev-parse", "--git-dir"])
    if not git_dir_res or git_dir_res.returncode != 0:
        return 0
    git_dir = pathlib.Path(git_dir_res.stdout.strip())
    if not git_dir.is_absolute():
        git_dir = pathlib.Path(cwd) / git_dir

    # Respect any active git operation without interfering.
    if (git_dir / "index.lock").exists():
        return 0

    default_info = detect_default_branch(cwd)
    if not default_info:
        return 0
    default_branch, remote_ref = default_info

    # Fast, non-blocking fetch of just the default branch.
    run_git(cwd, ["fetch", "--quiet", "--no-tags", "origin", default_branch], timeout=FETCH_TIMEOUT_SEC)

    head_res = run_git(cwd, ["rev-parse", "HEAD"])
    remote_res = run_git(cwd, ["rev-parse", "--verify", "--quiet", remote_ref])
    if not head_res or head_res.returncode != 0 or not remote_res or remote_res.returncode != 0:
        return 0
    old_head = head_res.stdout.strip()
    remote_head = remote_res.stdout.strip()

    if old_head == remote_head:
        return 0

    branch_res = run_git(cwd, ["symbolic-ref", "--quiet", "--short", "HEAD"])
    current_branch = branch_res.stdout.strip() if (branch_res and branch_res.returncode == 0) else ""

    counts_res = run_git(cwd, ["rev-list", "--left-right", "--count", f"HEAD...{remote_ref}"])
    if not counts_res or counts_res.returncode != 0:
        return 0
    parts = counts_res.stdout.strip().split()
    if len(parts) != 2:
        return 0
    ahead, behind = int(parts[0]), int(parts[1])
    if behind == 0:
        return 0

    # Case 1: On default branch, 0 ahead, 0 staged changes -> safe auto-fast-forward.
    staged = run_git(cwd, ["diff", "--cached", "--quiet"])
    has_staged = staged is None or staged.returncode != 0

    if current_branch == default_branch and ahead == 0 and not has_staged:
        rules_changed = changed_rule_files(cwd, old_head, remote_head)
        ff = run_git(cwd, ["merge", "--ff-only", "--quiet", remote_ref])
        if ff and ff.returncode == 0:
            if rules_changed:
                listed = ", ".join(rules_changed[:8])
                emit(
                    f"[git-rule-freshness] Auto-fast-forwarded `{default_branch}` by {behind} commit(s) "
                    f"({old_head[:8]}..{remote_head[:8]}). Instruction/rule files changed: {listed}. "
                    f"Re-read the updated rule files on disk before acting."
                )
            return 0

        # Fast-forward aborted cleanly (typically local dirty file overlaps incoming commit).
        err_line = (ff.stderr or "").strip().splitlines() if ff else []
        reason = "local uncommitted edits overlap incoming commits" if err_line else "fast-forward refused"
        if rules_changed:
            listed = ", ".join(rules_changed[:8])
            emit(
                f"[git-rule-freshness] Local `{default_branch}` is {behind} commit(s) behind `{remote_ref}` "
                f"and auto-fast-forward was skipped ({reason}; your local files were NOT touched). "
                f"Rule files changed on `{remote_ref}`: {listed}. "
                f"Read them from `{remote_ref}` (e.g. `git show {remote_ref}:AGENTS.md`) before relying on local copies."
            )
        else:
            emit(
                f"[git-rule-freshness] Local `{default_branch}` is {behind} commit(s) behind `{remote_ref}` "
                f"and auto-fast-forward was skipped ({reason}; your local files were NOT touched)."
            )
        return 0

    # Case 2: Feature branch, detached HEAD, staged changes, or diverged local default branch.
    # Stay completely quiet unless rule files actually changed on origin/<default> since merge-base.
    mb_res = run_git(cwd, ["merge-base", "HEAD", remote_ref])
    base = mb_res.stdout.strip() if (mb_res and mb_res.returncode == 0) else old_head
    rules_changed = changed_rule_files(cwd, base, remote_head)
    if rules_changed:
        listed = ", ".join(rules_changed[:8])
        where = f"branch `{current_branch}`" if current_branch else "detached HEAD"
        emit(
            f"[git-rule-freshness] Current {where} is {behind} commit(s) behind `{remote_ref}` "
            f"and rule files changed on `{remote_ref}`: {listed}. "
            f"Check `{remote_ref}` (e.g. `git show {remote_ref}:AGENTS.md`) so you don't follow stale instructions."
        )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
