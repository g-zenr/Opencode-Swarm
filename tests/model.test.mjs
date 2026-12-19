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
