<!-- Ported from pstack by Lauren Tan (MIT). Source: cursor/plugins@6e5454d3122958dd6a90e7299668a37cf2440ec3 pstack/skills/principle-laziness-protocol/SKILL.md. Changes: frontmatter turned into the When line, links mapped to this package. -->
# Laziness Protocol

**When:** Apply when refactoring, evaluating diff size, or tempted to add abstractions, layers, or signal threading. Bias toward deletion and the smallest change that solves the problem.

- **Consolidate decisions.** Do not repeat the same choice in several places. Put it behind one source of truth and pass the result as a simple flag.
- **Minimize the diff.** Make the smallest change that solves the problem. Fewer lines beat "elegant" boilerplate.
