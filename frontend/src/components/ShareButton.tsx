import { useState } from "react"
import { Link } from "lucide-react"
import { Button } from "./ui/button"
import { validCount, validPercent, type Offer, type Workload } from "../lib/estimate"
import { createShare } from "../lib/share"

export function ShareButton({
  offers,
  work,
  selected,
}: {
  offers: Offer[]
  work: Workload
  selected: string | null
}) {
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState("")
  const [url, setUrl] = useState("")
  const disabled =
    busy ||
    !offers.length ||
    offers.length > 20 ||
    ![work.input, work.output, work.requests].every(validCount) ||
    !validPercent(work.cachedPercent) ||
    Object.values(work).some((value) => value.length > 16)
  async function copy() {
    setBusy(true)
    setMessage("")
    setUrl("")
    try {
      const link = await createShare({
        models: offers.map((offer) => offer.id),
        workload: work,
        selected,
      })
      setUrl(link.url)
      const date = new Date(link.expires_at).toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
        timeZone: "UTC",
      })
      try {
        await navigator.clipboard.writeText(link.url)
        setMessage(`Link copied · expires ${date}`)
      } catch {
        setMessage(`Copy this link · expires ${date}`)
      }
    } catch (error) {
      setMessage(
        error instanceof Error && error.message === "limit"
          ? "Request limit reached. Try again shortly."
          : "Unable to create a link.",
      )
    } finally {
      setBusy(false)
    }
  }
  return (
    <>
      <Button variant="outline" disabled={disabled} onClick={() => void copy()}>
        <Link size={15} /> Copy link
      </Button>
      {message && (
        <div className="share-result">
          <span role="status">{message}</span>
          {url && (
            <input
              aria-label="Share link"
              readOnly
              value={url}
              onFocus={(event) => event.currentTarget.select()}
            />
          )}
        </div>
      )}
    </>
  )
}
