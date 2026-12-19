---
name: performance-review
description: Use for performance claims, slow endpoints, queues, rendering regressions, memory pressure and query changes.
---

# Measure the bottleneck

Define the user-facing metric and representative workload before changing code.
Keep revision, environment, dataset, concurrency, cache state and run count
comparable. Use local synthetic inputs and respect resource limits.

1. Capture baseline correctness and timing under the same conditions. Separate
   warm-up from measured runs. Inspect profiles, traces, query counts or resource
   usage to identify the limiting operation.
2. Test one hypothesis at a time. Recheck the result, error rate, memory and
   work completed so dropping behavior cannot look like a speedup.
3. Compare several runs, report spread and outliers, and use percentiles only
   when sample size supports them. Distinguish measurement noise from improvement.
4. Prefer a stable regression check like query count when wall-clock timing
   is too noisy for CI. Never run load tests on live services from this skill.

## Evidence

Give the command, input size, environment, samples, before/after values with
units and remaining tradeoffs. Without comparable measurements, describe the
hypothesis and leave the performance claim unverified.
