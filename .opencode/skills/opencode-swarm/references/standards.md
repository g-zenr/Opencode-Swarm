# Choosing standards and closing a run

For implementation, load the core skills by exact ID with the skill tool. Read
their sibling `../<id>/SKILL.md` files relative to the coordinator skill folder
if necessary. Inspect the project policy and the task as well as the path hints.
Load only relevant additional skills. A missing required standard is a coverage
gap. Do not silently substitute an unrelated plugin with a similar name.

| ID | Apply when | What to demonstrate |
| --- | --- | --- |
| poteto-mode | Core, before editing | Real caller, wrong assumption, smallest verified fix |
| anti-ai-slop | Core, on every diff | Names carry meaning, no fake work, redundant code removed |
| coding-standards | Core | Project conventions, clear failures and existing tooling |
| test-engineering | Core | Behavior map, red/green and regression evidence |
| independent-qa | Core, before closure | Fresh review plus an independently executed case |
| frontend-standards | UI, styles, layout, forms, accessible controls | Real browser path, keyboard, narrow and wide viewports |
| ui-design-system | UI, styles, layout, DESIGN.md | Intake case, DESIGN.md kept current, every value traced to a token, rubric result |
| backend-standards | APIs, jobs, domain services, integrations | Contract, failure response, retries and persisted result |
| database-standards | Queries, schemas, indexes, migrations | Disposable engine test, constraints and recovery |
| security-review | Trust boundaries, backend, persistence, identity or private data | Denied and permitted cases, unchanged state on rejection |
| architecture-review | Cross-module changes, public contracts, dependency shifts | Caller impact, ownership and alternatives |
| performance-review | Performance work or a speed claim | Comparable samples and unchanged behavior |
| reflection | Repeated defects or failed repair | Reproduction and a tested prevention mechanism |

`poteto-mode` routes to the ported `pstack-principles`. Use `pstack-swarm` for
ad-hoc fan-out, `pstack-arena` for competing designs and `pstack-interrogate` for
adversarial review. Their findings feed this gate and do not replace it.

These are work instructions, not twelve extra workers. Give each assigned agent
the relevant rule, ID, source path and required evidence in its brief. Read-only
roles can use their read tool on the files. The coordinator owns runtime checks.
For plan and audit, use relevant rules to structure findings without running
commands that change state. The isolated demo has its own acceptance criteria.

## Build and resume

1. Before editing record the base commit and state. Use a clean feature worktree
   for an attributable result. Keep `swarm-runs/` ignored locally. If the worktree
   contains unrelated work, preserve it and disclose any resulting ambiguity.
2. After integration, run the command from the project root. Use the actual
   skill location when installed elsewhere. Replace BASE with the starting SHA.

   ```sh
   python .opencode/skills/opencode-swarm/scripts/quality.py --base BASE
   ```

   Inspect the complete file list, including deletions and new files. Match it
   to the work plan. Add `--require frontend-standards performance-review` or
   other applicable optional IDs if the paths miss a concern. Repeat identical
   flags for both passes. Never drop a domain solely to bypass its review.
3. Resolve each blocking finding. Review warnings in context. Record each
   disposition with file, line and reason in the anti-ai-slop evidence. If a
   heuristic blocks valid behavior, report the false positive and keep the gate
   open. Do not change intended behavior just to suppress a finding.
4. Run actual project tests, including the independent case and any domain checks.
   Record the final revision fingerprint before review and after tests. Any
   change invalidates approval. Copy only the scan's `template` object into
   `swarm-runs/RUN/qa.json` using the edit tool. Supply distinct actual session
   IDs in `builders` and `reviewer`. Fill `reviews` from three distinct sessions
   independent of every builder. Specification checks each requested outcome
   and scope. Quality checks simplicity, failure behavior and standards.
   Integration checks the combined change against real callers and reruns a
   relevant case. Set `reviewer` to the integration reviewer. Each review
   needs a unique observed result and its own status. If three reviewers are
   unavailable, report the checks and leave release open.
   For each required ID replace PENDING with
   PASS only after confirming its rules. Put a concise observed result, command
   or artifact reference and unresolved limitations in `evidence`. Missing or
   failed evidence must remain visible. Do not fabricate measures or identities.
5. Inspect the [trusted check manifest](operations.md) and run the final check
   with the same base and optional domains. It executes project code.

   ```sh
   python .opencode/skills/opencode-swarm/scripts/gate.py release --base BASE --evidence swarm-runs/RUN/qa.json
   ```

   For an explicitly requested strict run append `--strict` and supply all metrics.
   Use percentages from 0 to 100 for `changed_lines` (≥90), `branches` (≥85),
   `mutation` (≥80), `acceptance` and `critical_flows` (both 100).
   Counts for `failed`, `critical_defects` and `unexplained_skips` must equal zero.
   Reference the original reports in the test evidence. Keep stricter project
   thresholds. Missing metrics cannot pass strict mode.
   Even in ordinary mode every numeric claim must match a newly run measurement.
   Leave unavailable values null. Resolve or explain skips and open findings.
6. Require REVIEWED plus actual independent review and checks for a build PASS.
   RECORD_ONLY validates the form. CHECKS_PASSED reports execution without review.
   SCANNED only reports the static scan. NO_CHANGES needs an explanation.
   Exit 1 indicates findings or failed validation. Exit 2 indicates a prerequisite
   or input problem. If checks are unavailable, report PARTIAL or BLOCKED.

## Limits

When a repository supplies `swarm.policy.json`, added imports are checked
against its rules. Editing the policy requests a full inventory. A deleted policy
requires review. See [verification](verification.md) for syntax and limitations.
The checker inspects final working files against a Git base, including staged,
unstaged and untracked non-ignored files. It does not inspect ignored outputs,
intermediate commits or index-only differences reverted in the working tree.
Review the staged diff separately before committing. Run from a trusted checkout.
Only the static quality.py helper avoids running project checks.
It checks selected web patterns, Python syntax and exceptions, skill references
and naming. Use the host parser and linter for complete syntax coverage. It cannot certify security,
rendering, architecture or real-world behavior. Evidence validation checks the
record and revision fingerprint. A human or independent agent must confirm the
claims against the artifacts.
