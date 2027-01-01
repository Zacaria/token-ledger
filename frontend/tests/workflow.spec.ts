import { test, expect } from "@playwright/test"
test("compare a quote, edit and validate usage, then reset", async ({ page, baseURL }) => {
  const external: string[] = []
  let reads = 0
  page.on("request", (r) => {
    if (new URL(r.url()).origin !== new URL("/", baseURL).origin) external.push(r.url())
    if (new URL(r.url()).pathname === "/api/prices") reads++
  })
  await page.goto("/")
  const picker = page.getByRole("button", { name: /of 6 models/ })
  await expect(picker).toHaveText(/3 of 6 models/)
  const panel = page.getByRole("region", { name: "Monthly estimate" })
  await expect(panel.locator(".price")).toContainText("$21.30")
  expect(reads).toBe(1)
  const history = page.getByRole("region", { name: "Price history" })
  await expect(history.getByRole("img", { name: /Monthly workload cost/ })).toBeVisible()
  await expect(history.locator(".sub")).toContainText(/(?:−|\+)\d+% since/)
  const icon = await history.locator(".section-icon svg").boundingBox()
  const title = await history.getByRole("heading").boundingBox()
  if (!icon || !title) throw new Error("The price history heading is not visible")
  expect(icon.height).toBeLessThan(30)
  expect(icon.y + icon.height).toBeLessThanOrEqual(title.y + title.height)
  const cached = page.getByLabel("Cached input (%)")
  await cached.fill("50")
  await expect(panel.locator(".price")).toContainText("$17.40")
  await cached.fill("101")
  await expect(cached).toHaveAttribute("aria-invalid", "true")
  await expect(panel.locator(".price")).toContainText("—")
  await page.getByRole("button", { name: "Reset" }).click()
  await expect(cached).toHaveValue("0")
  await expect(panel.locator(".price")).toContainText("$21.30")
  for (const [model, maker, provider] of [
    ["DeepSeek V3.2", "deepseek.png", "deepinfra.png"],
    ["GPT-OSS 120B", "openai.svg", "nanogpt.png"],
    ["Llama 3.3 70B", "meta.svg", "nanogpt.png"],
  ]) {
    const row = page.getByRole("row").filter({ hasText: model })
    for (const file of [maker, provider]) {
      const logo = row.locator(`img[src="/logos/${file}"]`)
      await expect(logo).toBeVisible()
      await expect
        .poll(() => logo.evaluate((img: HTMLImageElement) => img.naturalWidth))
        .toBeGreaterThan(0)
    }
  }
  await page.getByRole("button", { name: /^GPT-OSS 120B/ }).click()
  await expect(panel.locator('.total img[src="/logos/nanogpt.png"]')).toBeVisible()
  await expect(panel.locator(".price")).toContainText("$4.05")
  const requests = page.getByLabel("Daily requests")
  await requests.fill("2000")
  await expect(panel.locator(".price")).toContainText("$8.10")
  await requests.fill("-2")
  await expect(requests).toHaveAttribute("aria-invalid", "true")
  await expect(panel.locator(".price")).toContainText("—")
  await page.getByRole("button", { name: "Reset" }).click()
  await expect(panel.locator(".price")).toContainText("$4.05")
  await picker.click()
  await expect(page.getByRole("checkbox", { checked: true })).toHaveCount(3)
  await page.getByRole("searchbox").fill("gpt-oss-20b")
  await expect(page.getByRole("checkbox")).toHaveCount(1)
  expect(reads).toBe(1)
  await page.getByRole("checkbox").click()
  await expect(page.getByRole("checkbox")).toBeChecked()
  await expect(picker).toHaveText(/4 of 6 models/)
  await page.getByRole("button", { name: "Save", exact: true }).click()
  await page.getByRole("button", { name: "Clear", exact: true }).click()
  await expect(picker).toHaveText(/0 of 6 models/)
  await page.getByRole("button", { name: "Load", exact: true }).click()
  await expect(picker).toHaveText(/4 of 6 models/)
  await page.keyboard.press("Escape")
  await page.getByRole("button", { name: /^Remove OpenAI: gpt-oss-20b/i }).click()
  expect(reads).toBe(6)
  expect(external).toEqual([])
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})
