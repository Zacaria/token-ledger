import { useEffect, useState } from "react"
import { Activity } from "lucide-react"
import { money, type Offer, type Workload } from "../lib/estimate"
import { historyCosts, historyLabel, type HistoryPoint } from "../lib/history"

export function PriceHistory({ offer, work }: { offer: Offer; work: Workload }) {
  const [cache, setCache] = useState<Record<string, HistoryPoint[]>>({})
  const [failed, setFailed] = useState<Record<string, boolean>>({})
  useEffect(() => {
    if (cache[offer.id] || failed[offer.id]) return
    let live = true
    fetch(`/api/prices/history?model=${encodeURIComponent(offer.id)}`)
      .then((r) => {
        if (!r.ok) throw Error()
        return r.json()
      })
      .then((data) => {
        if (live) setCache((prev) => ({ ...prev, [offer.id]: data.models[0].points }))
      })
      .catch(() => {
        if (live) setFailed((prev) => ({ ...prev, [offer.id]: true }))
      })
    return () => {
      live = false
    }
  }, [offer.id, cache, failed])
  const points = historyCosts(cache[offer.id] ?? [], offer, work)
  const costs = points.map((p) => p.cost)
  const valid = costs.every((x): x is number => x !== null)
  const min = valid && costs.length ? Math.min(...costs) : 0
  const max = valid && costs.length ? Math.max(...costs) : 0
  const coords = valid
    ? costs
        .map(
          (cost, i) =>
            `${points.length === 1 ? 50 : 2 + (i * 96) / (points.length - 1)},${max === min ? 25 : 46 - ((cost - min) * 42) / (max - min)}`,
        )
        .join(" ")
    : ""
  return (
    <section className="history" aria-labelledby="history-heading">
      <div className="section-head">
        <div className="section-icon">
          <Activity aria-hidden="true" />
        </div>
        <h2 id="history-heading">Price history</h2>
      </div>
      <p className="sub">
        {failed[offer.id]
          ? "History unavailable"
          : !cache[offer.id]
            ? "Loading history…"
            : historyLabel(points)}
      </p>
      {coords && (
        <svg
          viewBox="0 0 100 50"
          preserveAspectRatio="none"
          role="img"
          aria-label={`Monthly workload cost from ${money(costs[0]!)} to ${money(costs[costs.length - 1]!)}`}
        >
          <polyline
            points={coords}
            fill="none"
            stroke="currentColor"
            strokeWidth="1"
            vectorEffect="non-scaling-stroke"
          />
        </svg>
      )}
    </section>
  )
}
