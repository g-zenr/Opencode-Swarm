"""Exercise real Git worktrees and local checks with deterministic process doubles."""
import json
import os
from pathlib import Path
from test_supervisor import SupervisorTests, task
import operations


def run():
    fixture = SupervisorTests()
    fixture.setUp()
    original = Path.cwd()
    try:
        plan = [task("alpha"), task("beta"), task("reader", writes=False),
                task("verify", after=["alpha", "beta", "reader"], writes=False)]
        fixture.plan.write_text(json.dumps(plan))
        os.chdir(fixture.repo)
        names = []
        for attempt in range(3):
            for jobs, writers in ([(1,1), (3,2)] if attempt % 2 == 0 else [(3,2), (1,1)]):
                name = f"run-{attempt}-{jobs}"
                state = fixture.run_cli("start", name, str(fixture.plan), "--model", "fixture/local",
                                        "--jobs", str(jobs), "--writers", str(writers), "--max-calls", "4")
                if state["status"] != "CANDIDATE" or state["calls"] != len(plan):
                    raise RuntimeError("benchmark fixture failed")
                for file in ("alpha.txt", "beta.txt"):
                    if (Path(state["candidate"]) / file).read_text() != "ok":
                        raise RuntimeError("missing expected writer output")
                names.append(name)
        result = operations.compare(names)
        if not result["comparable"]:
            raise RuntimeError(result["limitations"])
        result["status"] = "OFFLINE_FIXTURE"
        result["scope"] = "Local Git and test overhead only. Worker responses and token counts are synthetic."
        print(json.dumps(result, indent=2))
    finally:
        os.chdir(original)
        fixture.doCleanups()


if __name__ == "__main__":
    run()
