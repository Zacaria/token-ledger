import { estimate, type Offer, type Workload } from "./estimate"

export type HistoryPoint = {
  day: string
  provider: string
  input: number
  cache_read: number | null
  output: number
}
export type CostPoint = { day: string; cost: number | null }
export const historyCosts = (points: HistoryPoint[], offer: Offer, work: Workload): CostPoint[] =>
  points.map((point) => ({ day: point.day, cost: estimate({ ...offer, ...point }, work) }))
const date = (day: string) =>
  new Date(`${day}T00:00:00Z`).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  })
export function historyLabel(points: CostPoint[]) {
  if (!points.length) return "No history yet"
  if (points.length === 1) return `First recorded ${date(points[0].day)}`
  const first = points[0],
    last = points[points.length - 1]
  if (first.cost == null || last.cost == null || first.cost === 0) return `Since ${date(first.day)}`
  const pct = Math.round(((last.cost - first.cost) / first.cost) * 100)
  if (!pct) return `No change since ${date(first.day)}`
  return `${pct < 0 ? "−" : "+"}${Math.abs(pct)}% since ${date(first.day)}`
}

export function historyX(points: CostPoint[]) {
  if (!points.length) return []
  const dates = points.map(({ day }) => Date.parse(day))
  const span = dates[dates.length - 1] - dates[0]
  return dates.map((date) => (span === 0 ? 50 : 2 + ((date - dates[0]) * 96) / span))
}
