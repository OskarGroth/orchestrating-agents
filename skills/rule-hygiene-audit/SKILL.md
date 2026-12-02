---
name: rule-hygiene-audit
description: >-
  Audit a repository's AGENTS.md, policies, skills, docs, agent auto-memory, and executable
  linters/hooks for rule rot (over-generalized corrections, frustration dogma, memory-factory
  meta-rules, stale contradictions, git-skew, and authority drift) using an independent
  cross-model council. Use whenever you want to clean up, deduplicate, or audit repo rules,
  skills, or instructions, or notice agents following outdated or overly rigid rules.
---

# Rule Hygiene Audit (Cross-Model Council Procedure)

Eliminate rule bloat, over-corrected one-offs, memory-factory meta-rules, contradictory copies across skills, and overly rigid linters/hooks — **without weakening genuine standing decisions, privacy, or approval guardrails.**

## 1. Inventory Every Instruction & Enforcement Surface (Read-Only)

Before judging any rule, list every file a fresh agent or automated check reads in the target repo:
1. **Front doors & policies:** `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, subdirectory `AGENTS.md` files, `docs/*POLICY*`, `docs/DEVELOPMENT.md`, `docs/TESTING.md`, `README.md`.
2. **Skills:** `skills/*/SKILL.md`, `.claude/skills/*/SKILL.md`, `.agents/skills/*/SKILL.md`.
3. **Agent auto-memory files (CRITICAL — often the #1 hidden source of zombie rules):**
   - Claude Code project memory: `~/.claude/projects/<encoded-repo-path>/memory/MEMORY.md` and every `*.md` inside that folder (plus any retired sibling project slug if the repo moved).
   - Auto-memory loads silently into sessions even *after* repo docs are cleaned. Audit every memory file against canonical repo docs: **archive (never permanently delete)** stale/superseded notes into `archive/`, back up pre-edit originals, shrink rules already canonically owned in `AGENTS.md`/policy docs into pointers (so memory never drifts into a competing shadow policy), and verify **0 broken links** (`[text](file.md)` and `[[slug]]`) afterward. Keep only durable user preferences or local-machine context not owned by repo docs.
4. **Executable enforcers:** custom linters, copy checkers, pre-commit/git hooks, CI checks, and tests asserting rule text or hard blocks.
5. **Primary evidence:** `git log -p` on rule files, dated decision logs / reference docs, and the actual shipping codebase (never guess why a rule exists or whether a product fact is true).

## 2. Hunt the 9 Specific Failure Modes

Inspect every rule and enforcer strictly against primary evidence and shipping code for:

1. **Authority Drift (Root Cause):** Meta-rules that treat one-off remarks, single-case preferences, or unapproved agent proposals as binding permanent law until explicitly repealed. Fix the root cause first:
   - *Explicit standing decisions and approved plans bind within their agreed scope.*
   - *Corrections fix the specific mistake being corrected — never stretch or reverse them.*
   - *One-off views, small-sample observations, and unapproved proposals set defaults/guidance, never blanket bans.*
2. **Memory-Factory Meta-Rules & Tombstone Notes:** Rules in `AGENTS.md` or `MEMORY.md` that unconditionally tell agents *"whenever the user corrects or decides something, save it to memory"* (especially `"this time only"` decisions or removals). Fix these so **not writing a memory is the default**: act in code/scripts/docs/skills and stop; when asked to remove an instruction, delete it rather than creating a tombstone memory recording its removal; only save a memory if an ongoing preference cannot live in the repo and a fresh session would genuinely get it wrong without it.
3. **Over-Generalized Correction:** A fix for one concrete mistake stretched into a sweeping rule (e.g., *"don't make an existing user hunt for their key"* → *"put a key in every email"*; *"don't drop shipped features"* → *"every short script must enumerate all four features"*).
4. **Frustration Dogma:** A frustrated remark turned into literal rigid policy that breaks common sense or cancels real external constraints (always verify against actual context and replace mangled voice-to-text quotes with clean attributed paraphrases, preserving raw transcripts only in archive/audit files).
5. **Executable Overreach:** Linters, hooks, or tests enforcing a stricter rule than the policy itself—or policing fluid prose, copy, tone, or creative taste with regexes. Reserve deterministic checkers for **hard binary invariants** (security, release safety, secrets/PII, broken links, schema, localization sinks); fluid copy and taste belong in instructions and review. **Actually execute the checker against valid real-world examples** (and previously approved user wording) to prove false positives—and when a script polices fluid copy, recommend deleting it rather than stacking more regex patches.
6. **Stale & Contradictory Copies:** Superseded cutover fallbacks, expired dates, renamed tools/MCP servers, or rules duplicated across `AGENTS.md` and multiple `SKILL.md` files that drifted out of sync. Keep one canonical owner per rule and **link** from other files instead of copying prose.
7. **Missing Front-Door Pointers:** Live systems, dashboards, or canonical workflows that a brand-new agent reading `AGENTS.md` from top to bottom would completely miss.
8. **Zombie Auto-Memory (`~/.claude/projects/*/memory/`):** Stale project-state notes, pre-release locks, superseded style/tool preferences, or duplicated policy rules living in auto-memory that silently re-inject outdated behavior after repo docs are fixed. Always archive rather than permanently delete, list exact files to archive/prune in the decision table before touching them, and check for 0 broken links afterward.
9. **Git-Skew / Stale-Checkout Rule Rot:** Because `AGENTS.md`, policies, and skills live inside git, merged rule fixes silently fail to apply whenever a root checkout sits behind `origin/main` (common in worktree-heavy workflows). Always check `git rev-list --left-right --count HEAD...origin/main` at the start of an audit, verify findings against `origin/main`, and install a `SessionStart` freshness hook (see `hooks/git-rule-freshness.py`) that fast-forwards `main` via `git merge --ff-only` without requiring a clean working tree (so auto-generated IDE edits and untracked files survive untouched, overlapping edits make Git refuse the fast-forward without modifying local files + emit a turn-1 warning, and updated rule files prompt a turn-1 re-read).

## 3. Run a True Cross-Model Council Audit (Read-Only)

Do not audit with a single model — and **do not let an agent self-audit its own rules alone**:
1. **Why self-auditing fails:** An agent running inside its own harness (e.g., Claude Code) automatically loads the exact `AGENTS.md` and `memory/` rules it is supposed to challenge, making it prone to deferring to written constraints rather than questioning whether they are over-generalized.
2. **Require cross-model separation:** Run **at least two different model families** in read-only mode, with **at least one auditor running outside the target agent's auto-memory loader** (for example: **Gemini** orchestrating outside Claude memory + **Codex** running read-only in a clean sandbox + **Claude Opus** doing deep git/transcript archaeology and implementation, with its work audited blind by Codex). Give each auditor the files and failure modes — **never another auditor's conclusions**.
3. **Empirically execute checkers:** Have an outside-family auditor run linters, hooks, and scripts directly against valid real-world examples and previously approved user text to prove false positives rather than speculating.
4. **Synthesize & protect real guardrails:** Reconcile overlaps against `git log` / `origin/main` / live code, discard speculative noise, and explicitly list the **solid standing guardrails to keep untouched** (approvals, privacy, credentials, release authority, data protection, settled product contracts).

## 4. Present One Scannable Decision Table Before Editing Rules

Never silently rewrite standing rules without user confirmation:
- Group findings cleanly into:
  1. **Root Cause / Authority & Memory-Creation Rules**
  2. **Over-Generalized Bans → Scoped Defaults** (before → why → clean rewrite)
  3. **Executable Linter / Hook Overreach** (with reproduced false-positive examples)
  4. **Stale Contradictions, Zombie Memory & Missing Front-Door Pointers**
  5. **What Stays Untouched** (explicitly confirming core guardrails remain intact)
- Ask for **one single "Yes"** (or line-item tweaks) to execute the cleanup.

## 5. Apply, Test, and Pass Independent Blind Verification

Once approved:
1. **Fix the root cause first** (the authority and memory-creation rules in `AGENTS.md` / `MEMORY.md` / policy docs), then clean each rule, narrow any over-aggressive linter/hook, archive zombie memory notes with 0 broken links, and sync all referencing skills/READMEs to link to the canonical owner.
2. **Add regression tests** for every narrowed linter/hook check: verify valid real-world examples pass AND genuine violations still fail.
3. **Run the repo's verification suite** (unmodified tests/checks must pass).
4. **Independent Pass-2 Audit:** Have a read-only outside-family auditor verify the exact commit diff, execute any updated linter/hook checks, confirm untouched guardrails, and issue **`Verdict: Approved`** before reporting done.
