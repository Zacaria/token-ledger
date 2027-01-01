import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { expect, it, vi } from "vitest"
import { CatalogPicker } from "../src/components/CatalogPicker"

const saved = "token-ledger:model-selection:v1"
const existing = {
  id: "a",
  name: "Current",
  provider: "Fixture",
  input: 1,
  output: 2,
  cache_read: null,
  checked_at: "2026-12-01T00:00:00Z",
  stale: false,
}

async function openPicker(status: number) {
  const models = [
    { id: "gone", name: "Unavailable" },
    { id: "b", name: "Model B" },
  ]
  const prices = { source: "fixture", unavailable: 0, offers: [{ ...existing, ...models[1] }] }
  const onAdd = vi.fn()
  const onRemove = vi.fn()
  vi.stubGlobal("fetch", async (url: string) => {
    if (url.startsWith("/api/models?"))
      return { ok: true, json: async () => ({ models, count: 2 }) }
    if (url === "/api/prices?model=b") return { ok: true, json: async () => prices }
    return { ok: false, status }
  })
  render(
    <CatalogPicker
      offers={[existing]}
      loadingDefaults={false}
      onAdd={onAdd}
      onRemove={onRemove}
      onReplace={vi.fn()}
    />,
  )
  const user = userEvent.setup()
  await user.click(screen.getByRole("button", { name: /models selected/ }))
  await screen.findByRole("checkbox", { name: "Model B" })
  return { user, prices, onAdd, onRemove }
}

it.each(["Load", "Select visible"])(
  "continues after an unavailable model with %s",
  async (action) => {
    const { user, prices, onAdd, onRemove } = await openPicker(404)
    vi.stubGlobal("localStorage", {
      getItem: (key: string) => (key === saved ? JSON.stringify(["gone", "b"]) : null),
    })
    await user.click(screen.getByRole("button", { name: action }))
    expect(await screen.findByRole("status")).toHaveTextContent("1 model unavailable")
    expect(onAdd).toHaveBeenCalledWith(prices)
    expect(onRemove).not.toHaveBeenCalled()
  },
)

it("stops and reports the request budget when selecting a batch", async () => {
  const { user, onAdd } = await openPicker(429)
  await user.click(screen.getByRole("button", { name: "Select visible" }))
  expect(await screen.findByRole("status")).toHaveTextContent("Request budget reached")
  expect(onAdd).not.toHaveBeenCalled()
})
