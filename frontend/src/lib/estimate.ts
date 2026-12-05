export type Offer = {
  id: string
  name: string
  provider: string
  input: number
  cache_read: number | null
  output: number
  stale: boolean
  checked_at: string
}
export type Prices = { offers: Offer[]; unavailable: number; source: "live" | "fixture" }
export type Workload = { input: string; output: string; requests: string; cachedPercent: string }
export const initialWorkload: Workload = {
  input: "2000",
  output: "500",
  requests: "1000",
  cachedPercent: "0",
}
export function validCount(value: string) {
  return /^\d+$/.test(value) && Number(value) <= 1_000_000_000 && Number(value) > 0
}
export function validWorkload(work: Workload) {
  return (
    [work.input, work.output, work.requests].every(validCount) && validPercent(work.cachedPercent)
  )
}
export function estimate(offer: Offer, workload: Workload) {
  if (!validWorkload(workload)) return null
  const cachedShare = Number(workload.cachedPercent) / 100
  const inputRate =
    (1 - cachedShare) * offer.input + cachedShare * (offer.cache_read ?? offer.input)
  return (
    ((inputRate * Number(workload.input) + offer.output * Number(workload.output)) / 1e6) *
    Number(workload.requests) *
    30
  )
}
export function validPercent(value: string) {
  return /^(?:\d+(?:\.\d*)?|\.\d+)$/.test(value) && Number(value) <= 100
}
export const shortDate = (iso: string) =>
  new Date(iso).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  })
export const money = (value: number) =>
  value.toLocaleString("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
