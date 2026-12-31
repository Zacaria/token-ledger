import { expect, it, vi } from "vitest"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import App from "../src/App"
import { initialWorkload } from "../src/lib/estimate"

it("shows an expired link without loading starter prices", async () => {
  window.history.pushState({}, "", "/c/abc")
  const fetcher = vi.fn().mockResolvedValue({ ok: false, status: 410 })
  vi.stubGlobal("fetch", fetcher)
  try {
    render(<App />)
    expect(await screen.findByRole("heading", { name: "This link has expired" })).toBeVisible()
    expect(screen.getByRole("link", { name: "Start a new comparison" })).toHaveAttribute(
      "href",
      "/",
    )
    expect(fetcher).toHaveBeenCalledWith("/api/comparisons/abc")
    expect(fetcher).toHaveBeenCalledTimes(1)
  } finally {
    window.history.pushState({}, "", "/")
  }
})

function openSharedComparison(offers: { id: string; name: string }[]) {
  const share = { models: ["a", "b"], selected: "a", workload: initialWorkload }
  vi.stubGlobal("fetch", async (url: string) => {
    if (url === "/api/comparisons/abc") return { ok: true, json: async () => share }
    if (url === "/api/prices?model=a") return { ok: false }
    if (url === "/api/prices?model=b")
      return { ok: true, json: async () => ({ source: "fixture", offers }) }
    return { ok: false }
  })
  window.history.pushState({}, "", "/c/abc")
  try {
    render(<App />)
  } finally {
    window.history.pushState({}, "", "/")
  }
}

it("reports a missing shared model and shows the next available quote", async () => {
  const offer = {
    id: "b",
    name: "Model B",
    provider: "Provider B",
    input: 1,
    output: 2,
    cache_read: null,
    checked_at: "2026-12-01T00:00:00Z",
    stale: false,
  }
  openSharedComparison([offer])
  expect(await screen.findByRole("button", { name: "Inspect Model B" })).toHaveAttribute(
    "aria-pressed",
    "true",
  )
  expect(screen.getByRole("status")).toHaveTextContent("1 model in this shared comparison")
})

it.each([{ offers: [] }, { offers: [{ id: "other", name: "Unrelated" }] }])(
  "reports when no shared prices are available given $offers",
  async ({ offers }) => {
    openSharedComparison(offers)
    const message = await screen.findByText(/No prices are available for this shared comparison/)
    expect(message).toHaveAttribute("role", "status")
    expect(screen.queryByText(/Starter prices/)).toBeNull()
  },
)

it("recovers from catalog and quote failures, then validates the workload locally", async () => {
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce({ ok: false })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({ count: 1, models: [{ id: "a", name: "Test model" }] }),
    })
    .mockResolvedValueOnce({ ok: false, status: 429 })
    .mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        source: "fixture",
        unavailable: 0,
        offers: [
          {
            id: "a",
            name: "Test model",
            input: 0.26,
            cache_read: null,
            output: 0.38,
            provider: "Test provider",
            checked_at: "2026-12-01T00:00:00Z",
            stale: true,
          },
        ],
      }),
    })
  vi.stubGlobal("fetch", (url: string) =>
    url.startsWith("/api/prices/history")
      ? Promise.resolve({ ok: true, json: async () => ({ models: [{ points: [] }] }) })
      : url === "/api/prices"
        ? Promise.resolve({ ok: false })
        : fetcher(url),
  )
  const user = userEvent.setup()
  render(<App />)
  await user.click(screen.getByRole("button", { name: /models selected/ }))
  await screen.findByText(/Catalog unavailable/)
  expect(await screen.findByText(/Starter prices are unavailable/)).toBeVisible()
  await user.click(screen.getByRole("button", { name: "Retry" }))
  const add = await screen.findByRole("checkbox", { name: "Test model" })
  await user.click(add)
  expect(await screen.findByText(/Request budget reached/)).toBeVisible()
  await user.click(add)
  expect(await screen.findByText(/Last available price/)).toBeVisible()
  await user.keyboard("{Escape}")
  expect(screen.getByText(/uses its regular input rate/)).toBeVisible()
  await user.clear(screen.getByLabelText("Daily requests"))
  expect(screen.getByRole("alert")).toHaveTextContent("whole numbers")
  await user.click(screen.getByRole("button", { name: "Reset" }))
  expect(screen.queryByRole("alert")).toBeNull()
  expect(fetcher).toHaveBeenCalledTimes(4)
})
