import { render, screen } from "@testing-library/react"
import { expect, it } from "vitest"
import { ShareButton } from "../src/components/ShareButton"
import { initialWorkload } from "../src/lib/estimate"

it("explains the link limit only above 20 models", () => {
  const offers = Array.from({ length: 21 }, (_, i) => ({
    id: String(i),
    name: "Example",
    provider: "Fixture",
    input: 1,
    output: 2,
    cache_read: null,
    checked_at: "2026-12-01T00:00:00Z",
    stale: false,
  }))
  const props = { work: initialWorkload, selected: null }
  const { rerender } = render(<ShareButton {...props} offers={offers} />)
  const button = screen.getByRole("button", { name: "Copy link" })
  expect(button).toBeDisabled()
  expect(screen.getByRole("status")).toHaveTextContent("up to 20 models")

  rerender(<ShareButton {...props} offers={offers.slice(0, 20)} />)
  expect(screen.queryByRole("status")).toBeNull()
  expect(button).toBeEnabled()
})
