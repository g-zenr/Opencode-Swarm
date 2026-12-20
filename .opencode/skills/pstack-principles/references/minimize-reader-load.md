<!-- Ported from pstack by Lauren Tan (MIT). Source: cursor/plugins@6e5454d3122958dd6a90e7299668a37cf2440ec3 pstack/skills/principle-minimize-reader-load/SKILL.md. Changes: frontmatter turned into the When line, links mapped to this package. -->
# Minimize Reader Load

**When:** Apply when reviewing or shaping code that's hard to trace. Count layers between question and answer, and hidden state in the reader's head; collapse one-caller wrappers and shrink mutable scope.

Reader load is the work a reader must do to understand code. It has two independent axes: layers to trace between the question and the answer, and hidden or mutable state to hold in their head. Guard both.

- Collapse layers that only forward: wrappers with one caller, adapters with no second implementation, pass-through methods. Inline them.
- Shrink state scope: returns over mutations, locals over fields, fields over module state, module state over globals. Derive instead of sync.
- Name an invariant once at the boundary, not in every consumer.

The test: can a new reader answer "where does X come from?" and "what can change X?" in under 30 seconds? If not, cut layers or cut state.
