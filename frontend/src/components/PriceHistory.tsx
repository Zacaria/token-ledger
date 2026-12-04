import { useEffect, useState } from "react"
import { Activity } from "lucide-react"
import { money, type Offer, type Workload } from "../lib/estimate"
import { historyCosts, historyLabel, type HistoryPoint } from "../lib/history"

// One request per model for the whole page, shared by every mount.
const loads = new Map<string, Promise<HistoryPoint[]>>()

async function fetchHistory(id: string): Promise<HistoryPoint[]> {
  for (let attempt = 0; ; attempt++) {
    const r = await fetch(`/api/prices/history?model=${encodeURIComponent(id)}`)
    if (r.status === 429 && attempt < 2) {
      const wait = Math.min(Number(r.headers?.get("Retry-After")) || 5, 60)
      await new Promise((done) => setTimeout(done, wait * 1000))
      continue
    }
    if (!r.ok) throw Error()
    return (await r.json()).models[0].points
  }
}

function loadHistory(id: string) {
  let load = loads.get(id)
  if (!load) {
    load = fetchHistory(id)
    loads.set(id, load)
    load.catch(() => loads.delete(id))
  }
  return load
}

export function PriceHistory({ offer, work }: { offer: Offer; work: Workload }) {
  const [state, setState] = useState<{ id: string; points?: HistoryPoint[]; failed?: boolean }>()
  useEffect(() => {
    let live = true
    loadHistory(offer.id).then(
      (points) => live && setState({ id: offer.id, points }),
      () => live && setState({ id: offer.id, failed: true }),
    )
    return () => {
      live = false
    }
  }, [offer.id])
  const current = state?.id === offer.id ? state : undefined
  const points = historyCosts(current?.points ?? [], offer, work)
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
        {current?.failed
          ? "History unavailable"
          : !current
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
