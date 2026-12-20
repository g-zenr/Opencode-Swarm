import test from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { verify } from "../.opencode/skills/opencode-swarm/scripts/model.mjs"
import * as request from "../examples/overtime/domain/request.mjs"

const spec = JSON.parse(readFileSync(new URL("../examples/overtime/contract.json", import.meta.url)))
const adapter = step => ({ ...request, step })

test("all state/event pairs, including rejected operations, are checked", () => {
  const result = verify(spec, request)
  assert.equal(result.pairs, 45)
  assert.equal(result.unchanged, 39)
  assert.equal(result.states, 5)
  assert.equal(result.traces, 256)
  assert.deepEqual(result, verify(spec, request))
})

test("expose the shortest self-approval trace and preserve it as a regression", () => {
  const broken = adapter((state, event) =>
    request.step(state, event === "employee.approve" ? "leader.approve" : event))
  let example
  assert.throws(() => verify(spec, broken), err => {
    example = err.example
    return true
  })
  assert.deepEqual(example, { events: ["employee.submit", "employee.approve"], expected: spec.states.Pending })
  assert.equal(verify(spec, request, [example]).regressions, 1)
  assert.throws(() => verify(spec, broken, [example]), /regression/)
})

test("a second payroll payment violates the declared state", () => {
  const broken = adapter((state, event) => state.stage === "Paid" && event === "payroll.pay"
    ? { ...state, payments: 2 } : request.step(state, event))
  assert.throws(() => verify(spec, broken), err =>
    err.example.events.join() === "employee.submit,leader.approve,payroll.pay,payroll.pay")
})

test("reject unreachable, ambiguous or invalid contracts", () => {
  assert.throws(() => verify({ ...spec, transitions: [] }, request), /unreachable/)
  assert.throws(() => verify({ ...spec, transitions: [...spec.transitions, spec.transitions[0]] }, request), /duplicate/)
  assert.throws(() => verify({ ...spec, initial: "constructor" }, request), /initial/)
  assert.throws(() => verify({ ...spec, events: [] }, request), /events/)
  assert.throws(() => verify(spec, request, [{events: [], expected: {}}]), /regression/)
})

test("reject mutation of the input", () => {
  assert.throws(() => verify(spec, adapter(state => {
    state.stage = "Paid"
    return state
  })), /mutat/)
})

test("a thrown error still includes a replayable expected outcome", () => {
  const broken = adapter((state, event) => {
    if (event === "unknown") throw new Error("unsupported event")
    return request.step(state, event)
  })
  assert.throws(() => verify(spec, broken), error => {
    assert.deepEqual(error.example, { events: ["unknown"], expected: spec.states.Draft })
    return true
  })
})

test("CLI writes a failure case once and replays the same file after repair", async t => {
  const { mkdtempSync, rmSync, writeFileSync } = await import("node:fs")
  const { tmpdir } = await import("node:os")
  const { join, resolve } = await import("node:path")
  const { spawnSync } = await import("node:child_process")
  const { pathToFileURL } = await import("node:url")
  const folder = mkdtempSync(join(tmpdir(), "swarm-case-"))
  t.after(() => rmSync(folder, { recursive: true, force: true }))
  const sample = resolve("examples/overtime")
  for (const name of Object.keys(spec.requiredRegressions)) {
    writeFileSync(join(folder, name + ".json"), readFileSync(join(sample, "regressions", name + ".json")))
  }
  const good = join(sample, "domain/request.mjs")
  const bad = join(folder, "missed-tenant-check.mjs")
  writeFileSync(bad, `
    import * as api from "${pathToFileURL(good).href}"
    export const initial = api.initial
    export const step = (state, event) => api.step(state, event === "otherTenant.approve" ? "leader.approve" : event)
  `)
  const file = join(folder, "tenant.json")
  const command = (adapterPath, ...extra) => spawnSync(process.execPath,
    [".opencode/skills/opencode-swarm/scripts/model.mjs", join(sample, "contract.json"),
      adapterPath, folder, ...extra], { encoding: "utf8" })
  const failing = command(bad, "--save", file)
  assert.equal(failing.status, 1)
  assert.deepEqual(JSON.parse(readFileSync(file, "utf8")).events, ["employee.submit", "otherTenant.approve"])
  assert.match(command(bad).stderr, /regression failed/)
  const success = command(good)
  assert.equal(success.status, 0, success.stderr)
  assert.equal(JSON.parse(success.stdout).regressions, 3)
})

test("required regression paths cannot be removed, duplicated or replaced", async () => {
  const { checkRegressions } = await import("../.opencode/skills/opencode-swarm/scripts/model.mjs")
  const cases = Object.fromEntries(["retry", "self-approval"].map(name => [name,
    JSON.parse(readFileSync(new URL(`../examples/overtime/regressions/${name}.json`, import.meta.url)))]))
  checkRegressions(spec, cases)
  checkRegressions({}, {})
  assert.throws(() => checkRegressions(spec, {}), /missing/)
  for (const key of Object.keys(cases)) {
    assert.throws(() => checkRegressions(spec, { [key]: cases[key] }), /missing/)
  }
  assert.throws(() => checkRegressions(spec, { ...cases, retry: cases["self-approval"] }), /mismatch/)
  assert.throws(() => checkRegressions(spec, { ...cases, extra: cases.retry }), /duplicate/)
})
