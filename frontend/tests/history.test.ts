import { describe, expect, it } from "vitest"
import { historyCosts, historyLabel } from "../src/lib/history"
import { initialWorkload, type Offer } from "../src/lib/estimate"

describe("price history", () => {
  it("maps rates to workload costs and labels the change", () => {
    const offer: Offer = {
      id: "x",
      name: "x",
      provider: "p",
      input: 1,
      output: 1,
      cache_read: null,
      stale: false,
      checked_at: "",
    }
    const points = [
      { day: "2026-10-04", provider: "p", input: 2, output: 2, cache_read: null },
      { day: "2026-12-04", provider: "p", input: 1, output: 1, cache_read: null },
    ]
    const costs = historyCosts(points, offer, initialWorkload)
    expect(costs.map((p) => p.cost)).toEqual([150, 75])
    expect(historyLabel(costs)).toBe("−50% since Oct 4")
    expect(historyLabel(costs.slice(1))).toBe("First recorded Dec 4")
    expect(historyLabel([])).toBe("No history yet")
  })
})
