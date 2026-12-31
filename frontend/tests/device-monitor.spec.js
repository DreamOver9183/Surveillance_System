import { expect, test } from "@playwright/test";

const API_URL = process.env.E2E_API_URL ?? "http://localhost:18000";

test.describe("week6 device monitor", () => {
  test("renders devices and docs page", async ({ page }) => {
    await page.goto("/");

    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.getByRole("cell", { name: "North Lobby Camera" })).toBeVisible();
    await expect(page.getByRole("cell", { name: "Parking Entrance Camera" })).toBeVisible();

    const docs = await page.request.get(`${API_URL}/docs`);
    expect(docs.ok()).toBeTruthy();
    await expect.poll(async () => docs.text()).toContain("/api/devices");
  });

  test("maintenance camera does not expose live feed", async ({ page }) => {
    await page.goto("/");

    await page.locator("select[aria-label]").selectOption({ label: "Parking Entrance Camera" });
    await expect(page.locator(".camera-actions .primary-button")).toBeDisabled();
    await expect(page.locator("img.camera-video")).toHaveCount(0);
  });

  test("online camera streams through backend endpoints", async ({ page }) => {
    await page.goto("/");

    await page.locator("select[aria-label]").selectOption({ label: "North Lobby Camera" });
    await page.locator(".camera-actions .primary-button").click();

    const streamImage = page.locator("img.camera-video");
    await expect(streamImage).toBeVisible();
    await expect(streamImage).toHaveAttribute("src", /\/api\/devices\/1\/stream/);

    await expect
      .poll(async () => {
        const snapshot = await page.request.get(`${API_URL}/api/devices/1/snapshot`);
        return snapshot.status();
      })
      .toBe(200);

    const snapshot = await page.request.get(`${API_URL}/api/devices/1/snapshot`);
    expect(snapshot.headers()["content-type"]).toContain("image/jpeg");
  });

  test("can toggle face detection from the page", async ({ page }) => {
    await page.goto("/");

    await page.locator("select[aria-label]").selectOption({ label: "North Lobby Camera" });

    const toggleButton = page
      .locator(".camera-actions button")
      .filter({ hasText: /人臉偵測|face detection/i });
    await toggleButton.first().click();

    let response = await page.request.get(`${API_URL}/api/devices`);
    let devices = await response.json();
    expect(devices.find((device) => device.id === 1)?.face_detection_enabled).toBeTruthy();

    await toggleButton.first().click();
    response = await page.request.get(`${API_URL}/api/devices`);
    devices = await response.json();
    expect(devices.find((device) => device.id === 1)?.face_detection_enabled).toBeFalsy();
  });

  test("does not render chat assistant ui", async ({ page }) => {
    await page.goto("/");

    await expect(page.getByText("Gamma Lite AI 問答")).toHaveCount(0);
    await expect(page.locator(".chat-window")).toHaveCount(0);
    await expect(page.locator(".chat-form")).toHaveCount(0);
  });
});
