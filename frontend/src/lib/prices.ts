import type { Prices } from "./estimate"

export async function loadPrices(id?: string): Promise<Prices> {
  const r = await fetch(id ? "/api/prices?" + new URLSearchParams({ model: id }) : "/api/prices")
  if (!r.ok)
    throw Error(
      r.status === 429
        ? "Request budget reached. Try again later."
        : "Price unavailable. Try again later.",
    )
  return r.json()
}
