import { test, expect } from "@playwright/test"

test("navigate to the MCP inspector and call a tool", async ({ page, baseURL }) => {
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
  const search = page.getByRole("region", { name: "search_models" })
  await expect(search).toBeVisible()
  await expect(page.getByRole("region", { name: "get_prices" })).toBeVisible()
  await search.getByLabel("search").fill("deepseek")
  await search.getByRole("button", { name: "Call tool" }).click()
  await expect(search.getByRole("status")).toContainText("deepseek/deepseek-v3.2")
  expect(external).toEqual([])
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})
