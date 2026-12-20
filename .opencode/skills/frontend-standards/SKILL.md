---
name: frontend-standards
description: Use for UI, web, mobile, interaction, design-system or accessibility changes. Includes visual and browser verification.
---

# Build a usable interface

Trace one user journey from entry to persisted result. Inspect an adjacent screen,
the component library and tokens before creating UI. Reuse typography, spacing,
icons, form controls and interactions. Keep the main action clear. Avoid filler
cards, ornamental gradients, nested panels and generic dashboard copy that obscure
the task. Respect the product's visual language: load `ui-design-system` first,
run its intake on an unfamiliar codebase and build only from the project's `DESIGN.md`.

- Use native controls and meaningful labels. Verify keyboard order, visible focus,
  dialog focus return, error associations, readable contrast and zoom. Give icon
  buttons accessible names. Avoid color-only meaning and respect reduced motion.
- Implement first load, partial results, no data, filtered-empty, denied access,
  validation, network failure, retry and success where applicable. Prevent double
  submission and stale responses. Reconcile optimistic updates after failure.
- For tables, keep one source of truth for filters, pagination, sorting and export.
  Preserve selections deliberately. Handle long labels and localized dates and
  currency. Check mobile overflow and desktop density with realistic synthetic data.
- Use the real contract. Test that every visible action changes the intended state.
  Hiding a control never grants or revokes backend authorization.
- Exercise the changed path in a browser at narrow and wide sizes, keyboard-only,
  and with a failed response. Compare before/after screenshots or visual baselines
  when appearance matters. Verify persistence by reloading the affected record.

For static fixtures, name the critical screens and actions in a feature map.
Check visible results, layout, focus and reload at each size. Compare against
the approved baseline when available. Never auto-approve a changed screenshot.

## Evidence

Report route, viewport sizes, action, expected and observed result, keyboard and
failure cases, and artifact paths when captured. Mark missing browser evidence
PARTIAL for a user-visible change. A component build alone cannot verify rendering.
