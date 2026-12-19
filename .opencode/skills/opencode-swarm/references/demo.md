# Inventory exercise

Use the repository root as the working directory. Use the skill's actual base
directory for scripts if it lives elsewhere. Substitute the generated path for
RUN in commands. Use Python 3.10+ (`python`, `python3` or `py -3`).

1. Record the initial Git status. Create a new exercise and capture its path.
   For an explicit demo resume, use the existing verified path and skip creation.

   ```sh
   python .opencode/skills/opencode-swarm/scripts/demo.py new
   python .opencode/skills/opencode-swarm/scripts/demo.py check RUN
   python .opencode/skills/opencode-swarm/scripts/waves.py RUN/plan.json --jobs 2 --writers 2
   ```

2. A new exercise must fail with behavioral mismatches in both functions.
   A missing interpreter, exception or missing file is a setup failure.
   Record one actual counterexample per function. Inputs are nonnegative Python
   integers and capacity is positive. Results must be exact integers, even for
   values outside floating-point precision. There is no external data.
3. Spawn two distinct `swarm-builder` sessions before waiting for either.
   Give each its task from the printed wave, its own failing example, allowed
   domain and only its own file. Start no scouts here. Keep the checks, plan
   and skill unchanged. If delegation is unavailable report BLOCKED.
4. Wait for both reports. Inspect both files before executing them. Reject
   imports, side effects, test-specific branches or out-of-scope edits. Re-run
   the check. Only after success, request the review wave.

   ```sh
   python .opencode/skills/opencode-swarm/scripts/waves.py RUN/plan.json --done stock packs
   ```

5. Launch a fresh `swarm-reviewer` with the original contract, both paths and
   the checker path. Ask for an independent boundary case per function. The
   coordinator runs those cases and repeats the check on final files. A change
   after review requires fresh verification and review. Allow one repair round.
6. Compare tracked status with the baseline and inspect the ignored RUN directory.
   Only the generated plan and two modules belong there. Report the path, actual
   child IDs, model if observed, before/after results and reviewer verdict. Require
   two distinct builder sessions, a separate review, unchanged checks and 14/14
   for PASS. Report unavailable evidence honestly. A simulation is not a live pass.
   Keep the directory for inspection. Do not commit or publish the demo.
