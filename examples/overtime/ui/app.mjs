import { initial, step } from "../domain/request.mjs"

const stages = {
  Draft: ["Employee", "Send these hours to the line leader for review.",
    ["Submit request", "employee.submit"]],
  Pending: ["Line leader", "Review the hours before sending them to payroll.",
    ["Approve", "leader.approve"], ["Reject", "leader.reject"], ["Try self-approval", "employee.approve"]],
  Rejected: ["Employee", "The hours were declined. Resubmit to request a new review.",
    ["Resubmit", "employee.submit"]],
  Approved: ["Payroll", "The line leader approved these hours. Record them once.",
    ["Record payment", "payroll.pay"]],
  Paid: ["Payroll", "One entry recorded. A retry should leave the total unchanged.",
    ["Retry payment", "payroll.pay"]]
}

const get = id => document.getElementById(id)
let request = JSON.parse(sessionStorage.getItem("request")) ?? initial()

function render() {
  const [actor, hint, ...actions] = stages[request.stage]
  get("stage").textContent = request.stage
  get("stage").dataset.stage = request.stage
  get("entries").textContent = request.payments
  get("actor").textContent = actor
  get("hint").textContent = hint
  get("actions").replaceChildren(...actions.map(([label, event]) => {
    const button = document.createElement("button")
    button.textContent = label
    button.addEventListener("click", () => {
      const result = step(request, event)
      if (result === request) {
        get("message").textContent = event === "employee.approve"
          ? "The requester cannot approve this shift." : "Payment already recorded."
        return
      }
      request = result
      sessionStorage.setItem("request", JSON.stringify(request))
      get("message").textContent = ""
      render()
      get("actions").firstElementChild.focus()
    })
    return button
  }))
}

render()
