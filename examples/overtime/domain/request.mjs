// Synthetic actors represent already authenticated identities in this local exercise.
export function initial() {
  return { stage: "Draft", payments: 0 }
}

export function step(request, event) {
  switch (request.stage) {
    case "Draft":
    case "Rejected":
      if (event === "employee.submit") return { ...request, stage: "Pending" }
      break
    case "Pending":
      if (event === "employee.cancel") return { ...request, stage: "Draft" }
      if (event === "leader.reject") return { ...request, stage: "Rejected" }
      if (event === "leader.approve") return { ...request, stage: "Approved" }
      break
    case "Approved":
      if (event === "payroll.pay") return { stage: "Paid", payments: request.payments + 1 }
      break
  }
  return request
}
