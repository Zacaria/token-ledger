// Builds the official MCP Inspector web client (pinned below) for /inspector/.
// Usage: node inspector/build.mjs <output dir>
//
// Only the static browser client is shipped, preset to talk directly to this
// site's /mcp. The Inspector proxy server is never installed or run: it spawns
// processes and needs a token.
import { createHash } from "node:crypto"
import { execFileSync } from "node:child_process"
import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { dirname, join, resolve } from "node:path"
import { fileURLToPath } from "node:url"

const VERSION = "1.0.8"
const TARBALL = `https://registry.npmjs.org/@modelcontextprotocol/inspector-client/-/inspector-client-${VERSION}.tgz`
const INTEGRITY =
  "sha512-G//9vC6h/715yQHokptmXRehRMUQjaeKnqYC3ZqFVLjpcNwQr8WwaWDdiwrRVdKYt1ekNMJwpd87EHPBn3rJOg=="
const BASE = "/inspector/"

const out = process.argv[2]
if (!out) throw new Error("usage: node inspector/build.mjs <output dir>")
const here = dirname(fileURLToPath(import.meta.url))

const response = await fetch(TARBALL)
if (!response.ok) throw new Error(`${TARBALL}: HTTP ${response.status}`)
const tarball = Buffer.from(await response.arrayBuffer())
const digest = `sha512-${createHash("sha512").update(tarball).digest("base64")}`
if (digest !== INTEGRITY) throw new Error(`${TARBALL}: integrity ${digest}, expected ${INTEGRITY}`)

const work = mkdtempSync(join(tmpdir(), "inspector-"))
try {
  writeFileSync(join(work, "client.tgz"), tarball)
  // tar ships with Linux, macOS and Windows 10+.
  execFileSync("tar", ["-xzf", "client.tgz"], { cwd: work, stdio: "inherit" })
  const dist = join(work, "package", "dist")
  rmSync(out, { recursive: true, force: true })
  cpSync(dist, out, { recursive: true })
  cpSync(join(work, "package", "LICENSE"), join(out, "LICENSE"))
  cpSync(join(here, "preset.js"), join(out, "preset.js"))
  cpSync(join(here, "mobile.css"), join(out, "mobile.css"))

  // The client is built for the site root: move its absolute URLs under /inspector/
  // run the preset before the app module reads localStorage, and add the phone layout.
  const indexPath = join(out, "index.html")
  let html = readFileSync(indexPath, "utf8")
  html = html
    .replaceAll('"/assets/', `"${BASE}assets/`)
    .replaceAll('"/mcp.svg"', `"${BASE}mcp.svg"`)
  html = html.replace("<title>MCP Inspector</title>", "<title>MCP Inspector · Token Ledger</title>")
  html = html.replace(
    '<script type="module"',
    `<script src="${BASE}preset.js"></script>\n    <script type="module"`,
  )
  html = html.replace("</head>", `  <link rel="stylesheet" href="${BASE}mobile.css">\n  </head>`)
  if (!html.includes(`${BASE}preset.js`) || /"\/(assets\/|mcp\.svg)/.test(html))
    throw new Error("unexpected index.html layout in the Inspector client")
  writeFileSync(indexPath, html)
  console.log(`MCP Inspector client ${VERSION} -> ${resolve(out)}`)
} finally {
  rmSync(work, { recursive: true, force: true })
}
