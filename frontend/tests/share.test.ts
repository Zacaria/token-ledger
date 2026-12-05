import { expect, it } from "vitest"
import { shareIdFrom } from "../src/lib/share"

it("recognizes only bounded share paths", () => {
  expect(shareIdFrom("/c/abc-_/")).toBe("abc-_")
  expect(shareIdFrom("/")).toBeNull()
  expect(shareIdFrom("/c/a/b")).toBeNull()
  expect(shareIdFrom("/c/" + "a".repeat(65))).toBeNull()
})
