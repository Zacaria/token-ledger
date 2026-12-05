import type { Workload } from "./estimate"

type Share = { models: string[]; workload: Workload; selected: string | null; expires_at: string }
export function shareIdFrom(pathname: string) {
  return /^\/c\/([A-Za-z0-9_-]{1,64})\/?$/.exec(pathname)?.[1] ?? null
}
export async function createShare(payload: Omit<Share, "expires_at">) {
  const response = await fetch("/api/comparisons", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  })
  if (!response.ok) throw Error(response.status === 429 ? "limit" : "error")
  const result: { url: string; expires_at: string } = await response.json()
  return { url: new URL(result.url, location.origin).href, expires_at: result.expires_at }
}
export async function fetchShare(
  id: string,
): Promise<{ status: "ok"; share: Share } | { status: "expired" } | { status: "error" }> {
  try {
    const response = await fetch(`/api/comparisons/${id}`)
    if (response.status === 404 || response.status === 410) return { status: "expired" }
    if (!response.ok) return { status: "error" }
    return { status: "ok", share: await response.json() }
  } catch {
    return { status: "error" }
  }
}
