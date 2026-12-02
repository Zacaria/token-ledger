import { SlidersHorizontal } from "lucide-react"
import { Button } from "./ui/button"
import { initialWorkload, validCount, validPercent, type Workload } from "../lib/estimate"
const fields = [
  ["input", "Input tokens", "Per request"],
  ["output", "Output tokens", "Per request"],
  ["requests", "Daily requests", "Per day"],
] as const

export function WorkloadForm({
  work,
  onChange,
}: {
  work: Workload
  onChange: (value: Workload) => void
}) {
  const valid = fields.every(([key]) => validCount(work[key]))
  return (
    <section className="workload" id="workload">
      <div className="section-head">
        <div className="section-icon">
          <SlidersHorizontal />
        </div>
        <h2>Workload</h2>
        <Button variant="ghost" size="sm" onClick={() => onChange(initialWorkload)}>
          Reset
        </Button>
      </div>
      <p className="sub">Estimates use a 30-day month.</p>
      {fields.map(([key, label, unit]) => (
        <label key={key} className="field">
          <span>
            {label}
            <small>{unit}</small>
          </span>
          <input
            type="text"
            inputMode="numeric"
            value={work[key]}
            aria-label={label}
            aria-invalid={!validCount(work[key])}
            onChange={(e) => onChange({ ...work, [key]: e.target.value })}
          />
        </label>
      ))}
      <label className="field">
        <span>
          Cached input <small>Percent of input tokens</small>
        </span>
        <input
          type="text"
          inputMode="decimal"
          aria-label="Cached input (%)"
          value={work.cachedPercent}
          aria-invalid={!validPercent(work.cachedPercent)}
          onChange={(e) => onChange({ ...work, cachedPercent: e.target.value })}
        />
      </label>
      {!validPercent(work.cachedPercent) && (
        <p role="alert" className="invalid">
          Enter a cached input percentage from 0 to 100.
        </p>
      )}
      {!valid && (
        <p role="alert" className="invalid">
          Enter whole numbers from 1 to 1,000,000,000.
        </p>
      )}
    </section>
  )
}
