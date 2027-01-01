import type { Prices } from "./estimate"

export class PriceBudgetError extends Error {}

export async function loadPrices(id?: string): Promise<Prices> {
  const r = await fetch(id ? "/api/prices?" + new URLSearchParams({ model: id }) : "/api/prices")
  if (r.status === 429) throw new PriceBudgetError("Request budget reached. Try again later.")
  if (!r.ok) throw Error("Price unavailable. Try again later.")
  return r.json()
}
