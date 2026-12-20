// A finite-state conformance check for a synchronous, pure JSON reducer.
import { isDeepStrictEqual as same, parseArgs } from "node:util"
import { pathToFileURL } from "node:url"
import { readFileSync, readdirSync, writeFileSync } from "node:fs"
import { join } from "node:path"

function requireThat(ok, message) {
  if (!ok) throw new Error(message)
}

function transitionTable({ states, initial, events, transitions }) {
  requireThat(states && typeof states === "object" && !Array.isArray(states)
    && Object.hasOwn(states, initial) && typeof initial === "string", "invalid initial state")
  const names = Object.keys(states)
  requireThat(names.every((name, i) => name && !names.slice(0, i).some(k => same(states[k], states[name]))),
    "state names and values must be distinct")
  requireThat(Array.isArray(events) && events.length && events.every(e => typeof e === "string" && e)
    && events.length === new Set(events).size, "events must be unique nonempty strings")
  const table = new Map(names.map(name => [name, new Map()]))
  requireThat(Array.isArray(transitions), "missing transitions")
  for (const edge of transitions) {
    requireThat(Array.isArray(edge) && edge.length === 3, "invalid transition")
    const [from, event, to] = edge
    requireThat(table.has(from) && table.has(to) && events.includes(event), "undeclared state or event")
    requireThat(!table.get(from).has(event), "duplicate transition")
    table.get(from).set(event, to)
  }
  const reachable = new Set([initial])
  for (const name of reachable) {
    for (const destination of table.get(name).values()) reachable.add(destination)
  }
  requireThat(reachable.size === table.size, "unreachable states in contract")
  return table
}

export function verify(spec, adapter, regressions = [], seed = 2026) {
  const table = transitionTable(spec)
  const { initial, events, states } = spec
  const next = (name, event) => table.get(name).get(event) ?? name
  const start = () => {
    const state = adapter.initial()
    requireThat(same(state, states[initial]), "wrong initial result")
    return state
  }
  const advance = (state, event) => {
    const before = structuredClone(state)
    const result = adapter.step(state, event)
    requireThat(same(state, before), "adapter mutated input")
    return result
  }

  for (const example of regressions) {
    requireThat(Array.isArray(example?.events) && example.events.length > 0
      && example.events.every(event => events.includes(event)), "invalid regression events")
    const actual = example.events.reduce(advance, start())
    requireThat(same(actual, example.expected), "regression failed for " + example.events.join(", "))
  }

  const checkedStep = (state, event, expected, trace) => {
    try {
      const result = advance(state, event)
      requireThat(same(result, expected), "unexpected state")
      return result
    } catch (cause) {
      const error = new Error(`${cause.message} after ${trace.join(", ")}`, { cause })
      error.example = { events: [...trace], expected }
      throw error
    }
  }
  // Breadth first traversal retains the shortest witness for each reachable state.
  const queue = [{ name: initial, state: start(), trace: [] }]
  const visited = new Set([initial])
  let pairs = 0
  let unchanged = 0
  for (const { name, state, trace } of queue) {
    for (const event of events) {
      const target = next(name, event)
      const path = [...trace, event]
      const result = checkedStep(structuredClone(state), event, states[target], path)
      pairs++
      if (target === name) unchanged++
      if (!visited.has(target)) {
        visited.add(target)
        queue.push({ name: target, state: result, trace: path })
      }
    }
  }

  // Revisit states via alternate histories, including long runs of invalid operations.
  const traces = 256
  let random = seed >>> 0
  for (let run = 0; run < traces; run++) {
    let name = initial
    let state = start()
    const trace = []
    for (let i = 0; i < 32; i++) {
      random = (Math.imul(1664525, random) + 1013904223) >>> 0
      const event = events[Math.floor(random / 2 ** 32 * events.length)]
      trace.push(event)
      name = next(name, event)
      state = checkedStep(state, event, states[name], trace)
    }
  }
  return { states: visited.size, pairs, unchanged, seed, traces, stepsPerTrace: 32,
    regressions: regressions.length }
}

export function checkRegressions(spec, cases) {
  const required = spec.requiredRegressions ?? {}
  requireThat(typeof required === "object" && !Array.isArray(required), "invalid regression policy")
  for (const [name, events] of Object.entries(required)) {
    requireThat(Object.hasOwn(cases, name), "missing regression " + name)
    requireThat(same(cases[name].events, events), "regression sequence mismatch for " + name)
  }
  const seen = new Set()
  for (const value of Object.values(cases)) {
    const key = JSON.stringify(value.events)
    requireThat(!seen.has(key), "duplicate regression sequence")
    seen.add(key)
  }
}

function read(path) {
  return JSON.parse(readFileSync(path, "utf8").replace(/^\uFEFF/, ""))
}

async function main() {
  const { positionals, values } = parseArgs({ allowPositionals: true, options: {
    seed: { type: "string", default: "2026" }, save: { type: "string" }
  } })
  requireThat(positionals.length === 3, "usage: node model.mjs CONTRACT ADAPTER REGRESSIONS [--seed N] [--save NEW.json]")
  const [contract, module, folder] = positionals
  const seed = Number(values.seed)
  requireThat(Number.isInteger(seed) && seed >= 0 && seed <= 0xffffffff, "expected uint32 seed")
  const cases = readdirSync(folder).filter(name => name.endsWith(".json")).sort()
  const spec = read(contract)
  const examples = Object.fromEntries(cases.map(name => [name.slice(0, -5), read(join(folder, name))]))
  checkRegressions(spec, examples)
  const adapter = await import(pathToFileURL(module).href)
  try {
    const result = verify(spec, adapter, Object.values(examples), seed)
    result.cases = Object.keys(examples)
    console.log(JSON.stringify(result))
  } catch (error) {
    if (error.example) {
      const json = JSON.stringify(error.example, null, 2)
      console.error(json)
      if (values.save) {
        requireThat(values.save.endsWith(".json"), "use a new JSON path")
        writeFileSync(values.save, json + "\n", { flag: "wx" })
      }
    }
    throw error
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch(error => {
    console.error(error.message)
    process.exitCode = 1
  })
}
