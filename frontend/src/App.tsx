import { useEffect, useState } from "react"
import { motion, useReducedMotion } from "motion/react"
import {
  Activity,
  ArrowUpRight,
  BookOpen,
  Braces,
  Plug,
  ChartNoAxesColumn,
  X,
  CircleDollarSign,
  Database,
  Layers3,
  SlidersHorizontal,
  SquareTerminal,
} from "lucide-react"
import { PriceHistory } from "./components/PriceHistory"
import { CatalogPicker } from "./components/CatalogPicker"
import { ShareButton } from "./components/ShareButton"
import { fetchShare, shareIdFrom } from "./lib/share"
import { loadPrices } from "./lib/prices"
import { WorkloadForm } from "./components/WorkloadForm"
import { BrandMark } from "./components/BrandMark"
import { Button } from "./components/ui/button"
import {
  estimate,
  initialWorkload,
  money,
  shortDate,
  type Prices,
  type Workload,
} from "./lib/estimate"

export default function App() {
  const [data, setData] = useState<Prices>()
  const [defaults, setDefaults] = useState<"loading" | "ready" | "error">("loading")
  const [shareId] = useState(() => shareIdFrom(location.pathname))
  const [missingShared, setMissingShared] = useState<string[]>([])
  const [shareStatus, setShareStatus] = useState<"loading" | "ready" | "expired" | "error">(
    shareId ? "loading" : "ready",
  )
  const [work, setWork] = useState<Workload>(initialWorkload)
  const [selected, setSelected] = useState("")
  useEffect(() => {
    const abort = new AbortController()
    async function loadDefaults() {
      try {
        const prices = await loadPrices()
        if (!abort.signal.aborted) {
          setData(prices)
          setDefaults("ready")
        }
      } catch {
        if (!abort.signal.aborted) setDefaults("error")
      }
    }
    async function loadShared(id: string) {
      const result = await fetchShare(id)
      if (abort.signal.aborted) return
      if (result.status !== "ok") {
        setShareStatus(result.status)
        return
      }
      let combined: Prices | undefined
      const missing = new Set(result.share.models)
      for (const id of result.share.models) {
        try {
          const prices = await loadPrices(id)
          const offer = prices.offers.find((row) => row.id === id)
          if (!offer) continue
          combined = { ...prices, offers: [...(combined?.offers ?? []), offer] }
          missing.delete(id)
        } catch {
          // A missing quote should not prevent the remaining models loading.
        }
      }
      if (abort.signal.aborted) return
      setData(combined)
      setMissingShared([...missing])
      setWork(result.share.workload)
      setSelected(result.share.selected ?? "")
      setDefaults("ready")
      setShareStatus("ready")
    }
    if (shareId) void loadShared(shareId)
    else void loadDefaults()
    return () => abort.abort()
  }, [shareId])
  const reduced = useReducedMotion()
  function addModel(prices: Prices) {
    const offer = prices.offers[0]
    setMissingShared((missing) => missing.filter((id) => id !== offer.id))
    setData((previous) => ({
      ...prices,
      offers: [...(previous?.offers ?? []).filter((row) => row.id !== offer.id), offer],
    }))
    setSelected(offer.id)
  }
  const offers = data?.offers ?? []
  function removeModel(id: string) {
    setData((prev) => prev && { ...prev, offers: prev.offers.filter((o) => o.id !== id) })
  }
  const active = offers.find((o) => o.id === selected) ?? offers[0]
  const ranked = offers
    .map((offer) => ({ offer, cost: estimate(offer, work) }))
    .sort((a, b) => (a.cost ?? 0) - (b.cost ?? 0))
  const highest = Math.max(...ranked.map((o) => o.cost ?? 0), 0.000001)
  const current = active && estimate(active, work)
  return (
    <div className="shell">
      <header className="mast">
        <a href="/" className="brand">
          <span className="mark">
            <ChartNoAxesColumn size={23} strokeWidth={3} />
          </span>
          Token Ledger
        </a>
        <a href="#workload" className="navlink">
          <SlidersHorizontal size={15} />
          Estimator
        </a>
        <nav className="resource-nav" aria-label="Resources">
          <a href="/docs/" className="navlink">
            <BookOpen size={15} />
            Docs
          </a>
          <a href="/docs/swagger.html" className="navlink">
            <Braces size={15} />
            Swagger
          </a>
          <a href="/inspector/" className="navlink">
            <Plug size={15} />
            MCP inspector
          </a>
        </nav>
        <a href="https://inferindex.dev/api" className="source">
          Data source <ArrowUpRight size={14} />
        </a>
      </header>
      <main>
        <div className="intro">
          <div className="eyebrow">
            <span className="dot" /> INFERENCE PRICING
          </div>
          <h1>
            Cost <em>workbench.</em>
          </h1>
          <p>Compare model prices against your own token workload.</p>
        </div>
        {shareStatus === "loading" ? (
          <section className="empty-comparison">
            <p role="status">Loading shared comparison…</p>
          </section>
        ) : shareStatus === "expired" || shareStatus === "error" ? (
          <section className="empty-comparison">
            <h2>
              {shareStatus === "expired"
                ? "This link has expired"
                : "This shared comparison is unavailable right now."}
            </h2>
            {shareStatus === "expired" && <p>Shared links last 30 days.</p>}
            <a className="start-comparison" href="/">
              Start a new comparison
            </a>
          </section>
        ) : (
          <>
            <CatalogPicker
              offers={offers}
              loadingDefaults={defaults === "loading"}
              onAdd={addModel}
              onRemove={removeModel}
              onReplace={(prices) => {
                setSelected("")
                setMissingShared([])
                setData(prices)
                setDefaults("ready")
              }}
            >
              <ShareButton offers={offers} work={work} selected={active?.id ?? null} />
            </CatalogPicker>
            {!data || !active ? (
              <div className="workspace">
                <section className="empty-comparison">
                  <h2>Compare model rates</h2>
                  <p role="status">
                    {missingShared.length
                      ? "No prices are available for this shared comparison. Add a model from the catalog to try its quote."
                      : defaults === "loading"
                        ? "Loading starter prices…"
                        : defaults === "error"
                          ? "Starter prices are unavailable. Add a model from the catalog to try its quote."
                          : "Add a model from the catalog to estimate its monthly cost."}
                  </p>
                </section>
                <WorkloadForm work={work} onChange={setWork} />
              </div>
            ) : (
              <>
                {missingShared.length > 0 && (
                  <p className="notice" role="status">
                    Prices are unavailable for {missingShared.length}{" "}
                    {missingShared.length === 1 ? "model" : "models"} in this shared comparison. New
                    links include only the models shown.
                  </p>
                )}
                <section className="summary" aria-label="Monthly estimate">
                  <div className="total">
                    <div className="eyebrow">
                      <CircleDollarSign size={16} /> ESTIMATED MONTHLY COST
                    </div>
                    <div className="price" aria-live="polite">
                      {current != null ? money(current) : "—"} <small>/ mo</small>
                    </div>
                    <p>
                      <span className="brand-label">
                        <BrandMark brand={active.id.split("/")[0]} />
                        {active.name}
                      </span>
                      <i>/</i>
                      <span className="brand-label">
                        <BrandMark brand={active.provider} />
                        {active.provider}
                      </span>
                      {active.stale && " · Last available price"}
                    </p>
                  </div>
                  <div className="comparison">
                    <div className="eyebrow">
                      <Activity size={15} /> MODEL COMPARISON <span>USD / MO</span>
                    </div>
                    {ranked.map(({ offer, cost }) => (
                      <button
                        type="button"
                        key={offer.id}
                        className="bar-row"
                        aria-label={"Inspect " + offer.name}
                        aria-pressed={active.id === offer.id}
                        onClick={() => setSelected(offer.id)}
                      >
                        <div>
                          <span className="brand-label">
                            <BrandMark brand={offer.id.split("/")[0]} />
                            {offer.name}
                          </span>
                          <b>{cost != null ? money(cost) : "—"}</b>
                        </div>
                        <div className="track">
                          <motion.div
                            initial={false}
                            className={offer.id === active.id ? "chosen" : ""}
                            animate={{ width: `${((cost ?? 0) / highest) * 100}%` }}
                            transition={{ duration: reduced ? 0 : 0.32 }}
                          />
                        </div>
                      </button>
                    ))}
                  </div>
                </section>
                <PriceHistory offer={active} work={work} />
                <div className="workspace">
                  <section aria-labelledby="market-heading">
                    <div className="section-head">
                      <div className="section-icon">
                        <Layers3 />
                      </div>
                      <h2 id="market-heading">Model rates</h2>
                      <span className="pill">{offers.length} models</span>
                    </div>
                    <p className="sub">Quoted rates in USD per million tokens.</p>
                    <table>
                      <thead>
                        <tr>
                          <th>Model / provider</th>
                          <th>Input</th>
                          <th>Cached input</th>
                          <th>Output</th>
                          <th>
                            <span className="sr-only">Remove model</span>
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {offers.map((offer) => (
                          <tr key={offer.id} className={active.id === offer.id ? "active" : ""}>
                            <td>
                              <button
                                type="button"
                                className="model-btn"
                                onClick={() => setSelected(offer.id)}
                                aria-pressed={active.id === offer.id}
                              >
                                <BrandMark brand={offer.id.split("/")[0]} />
                                <span>
                                  <b>{offer.name}</b>
                                  <small className="brand-label">
                                    <BrandMark brand={offer.provider} />
                                    {offer.provider}
                                    {offer.stale ? " · Stale" : ""}
                                  </small>
                                </span>
                              </button>
                            </td>
                            <td>${offer.input}</td>
                            <td>{offer.cache_read == null ? "—" : `$${offer.cache_read}`}</td>
                            <td>${offer.output}</td>
                            <td>
                              <Button
                                variant="ghost"
                                size="icon-sm"
                                aria-label={"Remove " + offer.name}
                                onClick={() => removeModel(offer.id)}
                              >
                                <X size={14} />
                              </Button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    {offers.some((offer) => offer.cache_read == null) && (
                      <p className="sub">
                        A dash means the provider has no published cache-read rate. The estimate
                        uses its regular input rate.
                      </p>
                    )}
                    <div className="footnote">
                      <Database size={14} />
                      {data.source === "fixture" ? "Fixture prices" : "Provider prices"} · Selected
                      quote checked {shortDate(active.checked_at)}
                    </div>
                  </section>
                  <WorkloadForm work={work} onChange={setWork} />
                </div>
              </>
            )}
          </>
        )}
      </main>
      <footer>
        <span>
          <SquareTerminal size={15} /> Token Ledger
        </span>
        <a href="/api/v1">Public API</a>
        <span>
          Pricing data by InferIndex <ArrowUpRight size={13} />
        </span>
      </footer>
    </div>
  )
}
