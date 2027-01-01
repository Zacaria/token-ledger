import { test, expect } from "@playwright/test"

test("the MCP inspector link opens the official Inspector connected to /mcp", async ({
  page,
  baseURL,
}) => {
  const origin = new URL("/", baseURL).origin
  const external: string[] = []
  page.on("request", (request) => {
    const url = new URL(request.url())
    // The Inspector also asks its local proxy (port 6277) for defaults; no proxy is hosted.
    if (url.origin !== origin && url.port !== "6277") external.push(request.url())
  })
  await page.goto("/")
  const header = page.locator("header.mast")
  for (const [name, href] of [
    ["Docs", "/docs/"],
    ["Swagger", "/docs/swagger.html"],
    ["MCP inspector", "/inspector/"],
  ]) {
    const link = header.getByRole("link", { name, exact: true })
    await expect(link).toBeVisible()
    await expect(link).toHaveAttribute("href", href)
  }
  expect((await page.request.get("/docs/")).status()).toBe(200)
  expect((await page.request.get("/docs/swagger.html")).status()).toBe(200)
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await header.getByRole("link", { name: "MCP inspector" }).click()

  await expect(page).toHaveTitle("MCP Inspector · Token Ledger")
  await expect(page.locator("#transport-type-select")).toHaveText("Streamable HTTP")
  await expect(page.locator("#sse-url-input")).toHaveValue(`${origin}/mcp`)
  await expect(page.locator("#connection-type-select")).toHaveText("Direct")

  await page.getByRole("button", { name: "Connect" }).click()
  await expect(page.getByText("Connected", { exact: true })).toBeVisible()
  await page.getByRole("tab", { name: "Tools" }).click()
  await page.getByRole("button", { name: "List Tools" }).click()
  await page.getByText("search_models", { exact: true }).click()
  await page.locator("#search").fill("deepseek v3.2")
  await page.getByRole("button", { name: "Run Tool" }).click()
  await expect(page.getByText("Tool Result: Success")).toBeVisible()
  await expect(page.getByText('"deepseek/deepseek-v3.2"').first()).toBeVisible()

  expect(external).toEqual([])
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})
