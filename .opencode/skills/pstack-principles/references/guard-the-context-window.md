<!-- Ported from pstack by Lauren Tan (MIT). Source: cursor/plugins@6e5454d3122958dd6a90e7299668a37cf2440ec3 pstack/skills/principle-guard-the-context-window/SKILL.md. Changes: frontmatter turned into the When line, links mapped to this package. -->
# Guard the Context Window

**When:** Apply when context is filling up: large outputs, long files, repeated reads, fan-out planning. Route bulk to subagents; keep summaries in the main thread, not raw payloads.

**Why:** Context overflow degrades reasoning quality, creates compression artifacts, and halts progress.

**Pattern:**
- **Size phases and cap scope.** Limit files per phase, set turn budgets, account for mechanism costs.
