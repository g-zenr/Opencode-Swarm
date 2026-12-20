---
name: test-engineering
description: Use when planning or implementing behavioral tests, regression coverage, mutation checks and risk-based acceptance criteria.
---

# Design tests that can fail

Map each requirement to an observable outcome. Record the test name, layer,
fixture, expected result and failure that would falsify it. Choose the cheapest
layer that faithfully reproduces the risk.

- Work vertically. Add one example through a stable interface, observe the
  intended failure, make it pass and refactor while green. Keep assertions
  independent of the implementation. Check values and side effects.
- Cover boundaries, empty input, invalid transitions, denial, time and rounding
  where relevant. For state changes consider retry, concurrency, rollback,
  cancellation and recovery. Isolate fixtures, clocks and random seeds.
- Use unit tests for pure rules, real adapters for contract and persistence
  tests, and a browser or real CLI for critical journeys. Mock only controlled
  edges. Count distinct behaviors rather than generated permutations.
- Check sensitivity. Use the project's existing mutation runner on changed
  logic if available. Otherwise exercise a reversible fault in a disposable
  copy and confirm the expected test fails. A spot check gives no mutation score.
- Explain flaky failures, skipped cases and pre-existing failures. Never hide
  them by filtering out tests, reducing thresholds or retrying until green.

For finite workflows list independent state values and permitted edges.
Include denied actors and retries. Replay saved failure sequences first and
check every declared state/event pair. Exercise the real persistence layer separately.

For a Python release, assert the observable outcome directly in each mapped
test method. Compare the recorded assertion sites with the executed lines.
Change the expected value in a disposable copy to confirm the test can fail.

## Evidence

Return a requirement-to-test map and focused red/green results, plus applicable
regression results. Record actual coverage source, denominator, scoped revision
and gaps. Preserve existing stricter project requirements. Only report measured
metrics. Use the coordinator's strict profile when explicitly requested.
