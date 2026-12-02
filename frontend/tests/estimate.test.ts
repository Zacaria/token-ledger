import { expect, it } from "vitest"
import { estimate, initialWorkload, validCount } from "../src/lib/estimate"
const offer = {
  id: "test",
  name: "Test",
  provider: "Test",
  input: 0.26,
  cache_read: 0.13,
  output: 0.38,
  stale: false,
  checked_at: "2026-12-01T00:00:00Z",
}
it("calculates input and output charges for 30 days", () =>
  expect(estimate(offer, initialWorkload)).toBeCloseTo(21.3))
it("accepts zero-cost offers", () =>
  expect(estimate({ ...offer, input: 0, output: 0 }, initialWorkload)).toBe(0))
it.each([
  ["12.5", 20.325],
  ["50", 17.4],
  ["100", 13.5],
] as const)("bills %s percent of input at the cache-read rate", (cachedPercent, expected) => {
  expect(estimate(offer, { ...initialWorkload, cachedPercent })).toBeCloseTo(expected, 5)
})
it("preserves free cache reads and falls back to regular input for unquoted reads", () => {
  const workload = { ...initialWorkload, cachedPercent: "100" }
  expect(estimate({ ...offer, cache_read: 0 }, workload)).toBeCloseTo(5.7)
  expect(estimate({ ...offer, cache_read: null }, workload)).toBeCloseTo(21.3)
})
it.each(["", "-1", "100.1", "1e2", "Infinity"])(
  "rejects invalid cached share %s",
  (cachedPercent) => expect(estimate(offer, { ...initialWorkload, cachedPercent })).toBeNull(),
)
it.each(["", "-1", "12.5", "1e4", "0", "1000000001"])("rejects invalid counts %s", (v) =>
  expect(validCount(v)).toBe(false),
)
