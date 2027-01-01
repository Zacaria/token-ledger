import { test, expect } from "@playwright/test"

test("share and restore a comparison, then handle an expired link", async ({
  page,
  context,
  baseURL,
}) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"], {
    origin: new URL("/", baseURL).origin,
  })
  await page.goto("/")
  await expect(page.getByRole("button", { name: /3 of 6 models/ })).toBeVisible()
  await page.getByLabel("Cached input (%)").fill("50")
  await page.getByRole("button", { name: "Copy link" }).click()
  const link = page.getByLabel("Share link")
  await expect(link).toBeVisible()
  const url = await link.inputValue()
  await page.goto(url)
  await expect(page.getByRole("button", { name: /3 of 6 models/ })).toBeVisible()
  await expect(page.getByLabel("Cached input (%)")).toHaveValue("50")
  await expect(
    page.getByRole("region", { name: "Monthly estimate" }).locator(".price"),
  ).toContainText("$17.40")
  await page.goto("/c/doesnotexist0000000000")
  await expect(page.getByRole("heading", { name: "This link has expired" })).toBeVisible()
  await page.getByRole("link", { name: "Start a new comparison" }).click()
  await expect(page).toHaveURL(new URL("/", baseURL).href)
  await expect(page.getByRole("button", { name: /3 of 6 models/ })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})
