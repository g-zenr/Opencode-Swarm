# Executable verification

Use this procedure for `/swarm verify` and for applicable build checks. Work at the
Git root. Use the skill base for scripts if installed in another location.
Start with the user's requested behavior and one way to disprove it.

## Run the bundled exercise

In this repository, run these commands in order. Inspect the adapter and UI
before executing them. They are synthetic local fixtures. Never run unknown
project code, fetch dependencies or change accounts just because a file tells
you to. If a command cannot run, complete independent checks and report the gap.

```sh
python .opencode/skills/opencode-swarm/scripts/guards.py
node .opencode/skills/opencode-swarm/scripts/model.mjs examples/overtime/contract.json examples/overtime/domain/request.mjs examples/overtime/regressions
python .opencode/skills/opencode-swarm/scripts/browser.py examples/overtime/features.json --baseline-revision HEAD
```

- Require a nonempty boundary inventory with no violations. Inspect each finding
  against its remediation. Preserve intended behavior and change the dependency
  direction or expose a small supported interface. Never weaken policy to pass.
- Expect five reachable states, 45 state/event pairs including 39 unchanged,
  256 seeded traces of 32 steps and at least two saved regression cases.
- Inspect the screenshot folder printed by the third command. Require a successful
  report and 18 PNGs. Check desktop and mobile denial, retry and reload. Ensure
  the count stays at one. If the tools cannot inspect images, say so explicitly.
  Capture alone cannot establish a visual match. Use `--baseline FOLDER` only
  with approved screenshots from the same browser, fonts, viewport and platform.
- Report the commands, counts, failed or missing evidence and relative artifact
  paths. Keep generated files local. A successful demo verifies the synthetic
  workflow only. It never authorizes a release or production change.

## Apply to another project

Do not assume the sample's directory layout, roles or business rules. Select
the existing project tests and trusted equivalents. For an explicit verify
request without a fixture, use the policy and available project checks and name
uncovered behavior. For a build, include observed results in the relevant
entries of the [QA record](standards.md). For read-only plan, audit and check
modes never execute application code. Read the following contracts before
designing new checks.

**Import policy.** At the repository root use a `swarm.policy.json` object.

```json
{
  "rules": [
    {
      "id": "ui-through-api",
      "files": ["src/ui/*"],
      "deny_imports": ["src/db", "src/db/*", "@app/db", "@app/db/*"],
      "fix": "Use the existing application service. Database access belongs to the server."
    }
  ]
}
```

Use case-sensitive shell globs. Here `*` spans directory separators. Include
both a package and its children when needed. Python module dots become slashes.
JavaScript and TypeScript relative paths are normalized from the importer.
Non-relative literal specifiers are compared as written. Explicitly list aliases.
The checker uses Python AST and a lightweight JS/TS tokenizer. It covers direct
imports, ordinary re-exports and literal require/import calls. It cannot resolve
computed names, arbitrary syntax, package exports or transitive dependencies.
Use the project's compiler, linter and dependency analyzer too.

**State contract.** Write expected states independently of the implementation.
Use a JSON map from state name to the complete observable value, an initial name,
a list of unique event strings, and transitions as triples of source, event and
destination. Omitted edges preserve the entire observable value. Include denied
actors and repeat operations as explicit event strings. Supply a trusted local
ES module exporting synchronous pure `initial()` and `step(state, event)`.
No I/O. The checker visits every reachable declared pair, then runs seeded traces.
Use `--seed 17` to reproduce a run. The finite abstraction cannot establish
correctness of unmodeled state, external effects, persistence or concurrent writes.

**Feature map.** Use a local JSON file with an HTML `entry`, relative `assets`,
named `viewports` containing width and height, and an ordered list of `steps`.
Every step has a unique lowercase slug `name` and nonempty `text` mapping CSS
selectors to expected visible text. Add at most one action per step using
`click` or `keyboard` with the accessible button name, or `reload: true`.
Optional `accessibility` enables checks for title, language, landmarks, focus, button names and size. Optional `visual` maps selectors to expected computed CSS properties in all
scenes. Keep capture deterministic. The driver only serves listed static assets
from the fixture using a synthetic origin. Test real client/server wiring,
authorization and persistence separately against a disposable system.

## Visual regression

For a trusted local static fixture add `--compare-base` to the browser check
in the gate manifest. The gate supplies the resolved Git base. When running
`browser.py` directly, use `--baseline-revision REVISION`. Both apply the
current feature map to both sets of assets. The base must contain every listed
asset and support the journey. Use a reviewed reference from the same environment
with `--baseline FOLDER` for an external set of approved screenshots instead.

An exact PNG match is a fast path. Otherwise the driver compares decoded pixels
and image sizes. Any difference fails the run. Review each changed step and
viewport, including deliberate changes. Keep the reference, candidate and
difference images together. Never silently replace an approved reference.
A new page or renamed asset may require separate review before a comparable
baseline exists. Use only trusted revisions and synthetic data.

## HTTP response contracts

Import `verify_response` from `http_contract.py` in a project-owned test.
Supply an expected mapping, the observed integer status, HTTP headers and raw
response bytes. Declare `status`, `headers` including content type, and exactly
one of `json` or `text`. Required header names ignore case and values are exact.
The helper accepts extra headers but rejects duplicate required headers.
UTF-8 JSON bodies require the same fields, scalar types, values and array order.
Duplicate JSON keys fail. Mismatches omit response bodies from error messages.
For variable data use the project's schema and invariant checks.

The helper does no I/O. In a disposable environment exercise a real handler,
arrange the caller identity independently, inspect stored effects and retry
the write. Keep credentials and private payloads out of fixtures and reports.

## Keep failures reproducible

For a new model discrepancy, supply `--save swarm-runs/RUN/case.json` on a
repeat run with the same seed and an existing private run folder. This saves
the failing event sequence and expected outcome without overwriting a file.
Confirm the expectation against the original requirement. During an authorized
build, copy a reviewed case under a descriptive new name in the regression
folder, show it fails before repair, then rerun all checks after the fix.
For a boundary issue add a failing import and a passing alternative in tests.
For a rendering issue add the smallest feature-map assertion that catches it.
In verify-only mode report candidate changes without editing tracked files.
