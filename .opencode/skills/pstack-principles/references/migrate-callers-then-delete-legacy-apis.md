<!-- Ported from pstack by Lauren Tan (MIT). Source: cursor/plugins@6e5454d3122958dd6a90e7299668a37cf2440ec3 pstack/skills/principle-migrate-callers-then-delete-legacy-apis/SKILL.md. Changes: frontmatter turned into the When line, links mapped to this package. -->
# Migrate Callers Then Delete Legacy APIs

**When:** Apply when introducing a new internal API while old callers still exist. Migrate callers and delete the old API in the same wave instead of preserving compatibility layers.

- Update tests to assert the new contract, and delete tests that only protect pre-refactor implementation details

**When this applies:**
- No external users depend on backward compatibility
- The project can absorb coordinated breaking changes
- The new API is part of a simplification or refactor initiative
