import { test, expect } from "@playwright/test"

const webCommand =
  "npx -y @modelcontextprotocol/inspector --server-url https://token-ledger.havesomecode.io/mcp --transport http"

test("the MCP inspector link gives the command for the official Inspector", async ({
  page,
  context,
  baseURL,
}) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"], { origin: baseURL })
  const external: string[] = []
  page.on("request", (request) => {
    if (new URL(request.url()).origin !== new URL(baseURL!).origin) external.push(request.url())
  })
  await page.goto("/")
  const header = page.locator("header.mast")
  for (const [name, href] of [
    ["Docs", "/docs/"],
    ["Swagger", "/docs/swagger.html"],
    ["MCP inspector", "/docs/mcp-inspector.html"],
  ]) {
    const link = header.getByRole("link", { name, exact: true })
    await expect(link).toBeVisible()
    await expect(link).toHaveAttribute("href", href)
  }
  expect((await page.request.get("/docs/")).status()).toBe(200)
  expect((await page.request.get("/docs/swagger.html")).status()).toBe(200)
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await header.getByRole("link", { name: "MCP inspector" }).click()

  await expect(page.getByRole("heading", { name: "MCP inspector" })).toBeVisible()
  const command = page.locator(".command").first()
  await expect(command.locator("code")).toHaveText(webCommand)
  await command.getByRole("button", { name: "Copy" }).click()
  await expect(command.getByRole("button", { name: "Copied" })).toBeVisible()
  // The CI stack serves plain http on a non-local host, where the async clipboard does not exist.
  if (await page.evaluate(() => isSecureContext))
    expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(webCommand)
  await expect(command.getByRole("button", { name: "Copy" })).toBeVisible({ timeout: 4000 })

  const screenshot = page.getByRole("img", {
    name: /official MCP Inspector connected to Token Ledger/,
  })
  await expect(screenshot).toBeVisible()
  expect(
    await screenshot.evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 0),
  ).toBe(true)
  await expect(page.locator(".command").nth(1).locator("code")).toContainText(
    "--cli https://token-ledger.havesomecode.io/mcp",
  )
  await expect(page.getByRole("link", { name: "MCP Inspector documentation" })).toHaveAttribute(
    "href",
    "https://modelcontextprotocol.io/docs/2026-07-28/tools/inspector",
  )
  expect(external).toEqual([])
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})
