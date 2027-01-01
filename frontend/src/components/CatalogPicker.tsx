import { useEffect, useState } from "react"
import { Popover } from "radix-ui"
import {
  Bookmark,
  Check,
  ChevronsUpDown,
  Filter,
  FolderOpen,
  RotateCcw,
  Search,
} from "lucide-react"
import { BrandMark } from "./BrandMark"
import { Button } from "./ui/button"
import type { Offer, Prices } from "../lib/estimate"
import { loadPrices, PriceBudgetError } from "../lib/prices"
import type { ReactNode } from "react"

type Model = { id: string; name: string }
type Catalog = { models: Model[]; count: number; stale: boolean }
const storageKey = "token-ledger:model-selection:v1"

export function CatalogPicker({
  offers,
  loadingDefaults,
  onAdd,
  onRemove,
  onReplace,
  children,
}: {
  offers: Offer[]
  loadingDefaults: boolean
  onAdd: (prices: Prices) => void
  onRemove: (id: string) => void
  onReplace: (prices: Prices | undefined) => void
  children?: ReactNode
}) {
  const [open, setOpen] = useState(false)
  const [draft, setDraft] = useState("")
  const [base, setBase] = useState<Catalog>()
  const [page, setPage] = useState<{ term: string; catalog: Catalog }>()
  const [retry, setRetry] = useState(0)
  const [searchError, setSearchError] = useState("")
  const [message, setMessage] = useState("")
  const [pending, setPending] = useState(false)
  const [selectedOnly, setSelectedOnly] = useState(false)
  const term = draft.trim().toLowerCase()
  const full = base && base.count === base.models.length
  const query = base && !full && open && !selectedOnly ? term : ""
  // biome-ignore lint/correctness/useExhaustiveDependencies: the Retry button bumps `retry` to run the search again
  useEffect(() => {
    setSearchError("")
    if (!query && base) return
    const abort = new AbortController()
    const timer = window.setTimeout(
      async () => {
        try {
          const r = await fetch("/api/models?" + new URLSearchParams({ search: query }), {
            signal: abort.signal,
          })
          if (!r.ok)
            throw Error(
              r.status === 429 ? "Catalog request budget reached." : "Catalog unavailable.",
            )
          const catalog: Catalog = await r.json()
          if (abort.signal.aborted) return
          if (query) setPage({ term: query, catalog })
          else setBase(catalog)
        } catch (e) {
          if (!abort.signal.aborted)
            setSearchError(e instanceof Error ? e.message : "Catalog unavailable.")
        }
      },
      query ? 400 : 0,
    )
    return () => {
      window.clearTimeout(timer)
      abort.abort()
    }
  }, [query, base, retry])
  const catalog = query && page?.term === query ? page.catalog : base
  const selected = new Set(offers.map((o) => o.id))
  const models = new Map<string, Model>()
  for (const model of [...offers, ...(selectedOnly ? [] : (catalog?.models ?? []))]) {
    if ((model.id + " " + model.name).toLowerCase().includes(term)) models.set(model.id, model)
  }
  const visible = [...models.values()].sort(
    (a, b) => Number(selected.has(b.id)) - Number(selected.has(a.id)),
  )
  const busy = pending || loadingDefaults
  async function act(fn: () => Promise<void> | void) {
    setMessage("")
    setPending(true)
    try {
      await fn()
    } catch (e) {
      setMessage(e instanceof Error ? e.message : "Unable to update selection.")
    } finally {
      setPending(false)
    }
  }
  async function addMissing(ids: Iterable<string>) {
    let failed = 0
    for (const id of ids) {
      if (selected.has(id)) continue
      let prices: Prices
      try {
        prices = await loadPrices(id)
      } catch (error) {
        if (error instanceof PriceBudgetError) throw error
        failed++
        continue
      }
      if (prices.offers.some((offer) => offer.id === id)) onAdd(prices)
      else failed++
    }
    if (failed) throw Error(`${failed} model${failed === 1 ? "" : "s"} unavailable.`)
  }
  async function restore() {
    const stored = localStorage.getItem(storageKey)
    if (!stored) throw Error("No saved selection on this device.")
    const ids: unknown = JSON.parse(stored)
    if (!Array.isArray(ids) || !ids.every((id) => typeof id === "string" && id.length <= 255))
      throw Error("Invalid saved selection.")
    if (!ids.length) {
      onReplace(undefined)
      return
    }
    const wanted = new Set<string>(ids)
    // Only remove other rows after all requested additions succeed.
    await addMissing(wanted)
    for (const o of offers) if (!wanted.has(o.id)) onRemove(o.id)
    setMessage("Selection loaded.")
  }
  return (
    <section className="catalog" aria-label="Model catalog">
      <span className="catalog-label">Comparison models</span>
      <Popover.Root
        open={open}
        onOpenChange={(v) => {
          setOpen(v)
          if (!v) {
            setDraft("")
            setSelectedOnly(false)
            setMessage("")
          }
        }}
      >
        <Popover.Trigger asChild>
          <Button variant="outline" className="picker-trigger">
            {base ? `${offers.length} of ${base.count} models` : `${offers.length} models selected`}{" "}
            <ChevronsUpDown size={15} />
          </Button>
        </Popover.Trigger>
        <Popover.Portal>
          <Popover.Content
            align="start"
            sideOffset={5}
            collisionPadding={12}
            aria-label="Select comparison models"
            className="model-popover"
            onKeyDown={(event) => {
              if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return
              const rows = [
                ...event.currentTarget.querySelectorAll<HTMLInputElement>(
                  'input[type="checkbox"]:enabled',
                ),
              ]
              if (!rows.length) return
              event.preventDefault()
              const index = rows.indexOf(document.activeElement as HTMLInputElement)
              const next =
                event.key === "ArrowDown" ? index + 1 : (index <= 0 ? rows.length : index) - 1
              rows[next % rows.length].focus()
            }}
          >
            <div className="picker-search">
              <label>
                <Search size={16} />
                <input
                  aria-label="Search models"
                  type="search"
                  placeholder="Search models…"
                  value={draft}
                  maxLength={100}
                  onChange={(e) => setDraft(e.target.value)}
                />
              </label>
              <Button
                size="icon-sm"
                variant="outline"
                aria-label="Show selected models only"
                aria-pressed={selectedOnly}
                onClick={() => setSelectedOnly((v) => !v)}
              >
                <Filter size={15} />
              </Button>
            </div>
            <div className="picker-results">
              {visible.map((model) => (
                <label key={model.id} className="picker-option">
                  <BrandMark brand={model.id.split("/")[0]} />
                  <span>{model.name}</span>
                  <input
                    type="checkbox"
                    checked={selected.has(model.id)}
                    disabled={busy}
                    onChange={() =>
                      void act(async () => {
                        if (selected.has(model.id)) onRemove(model.id)
                        else onAdd(await loadPrices(model.id))
                      })
                    }
                  />
                </label>
              ))}
              {searchError ? (
                <div role="status">
                  {searchError}{" "}
                  <button type="button" onClick={() => setRetry((r) => r + 1)}>
                    Retry
                  </button>
                </div>
              ) : !selectedOnly && (!base || (query && page?.term !== query)) ? (
                <p role="status">Searching…</p>
              ) : !visible.length ? (
                <p role="status">No matching models.</p>
              ) : catalog && !selectedOnly && catalog.count > catalog.models.length ? (
                <p>
                  Showing the first {catalog.models.length} matches. Refine your search for more.
                </p>
              ) : null}
              {catalog?.stale && <p>Showing cached catalog results.</p>}
            </div>
            <div className="picker-actions">
              <Button
                size="sm"
                variant="ghost"
                disabled={busy || !offers.length}
                onClick={() => onReplace(undefined)}
              >
                Clear
              </Button>
              <Button
                size="sm"
                variant="ghost"
                disabled={busy || !visible.some((m) => !selected.has(m.id))}
                onClick={() => void act(() => addMissing(visible.map((m) => m.id)))}
              >
                Select visible <Check />
              </Button>
              <Button
                size="sm"
                variant="ghost"
                className="picker-reset"
                disabled={busy}
                onClick={() => void act(async () => onReplace(await loadPrices()))}
              >
                Reset to default <RotateCcw />
              </Button>
              <Button
                size="sm"
                variant="ghost"
                disabled={busy}
                onClick={() =>
                  void act(() => {
                    localStorage.setItem(storageKey, JSON.stringify([...selected]))
                    setMessage("Selection saved on this device.")
                  })
                }
              >
                Save <Bookmark />
              </Button>
              <Button size="sm" variant="ghost" disabled={busy} onClick={() => void act(restore)}>
                Load <FolderOpen />
              </Button>
            </div>
            {message && (
              <p role="status" className="picker-status">
                {message}
              </p>
            )}
          </Popover.Content>
        </Popover.Portal>
      </Popover.Root>
      {children}
    </section>
  )
}
