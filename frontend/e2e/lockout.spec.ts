import { expect, test } from "@playwright/test";
import { pageAlert, unique } from "./helpers";

// Needs the backend's rate limiting ON (the default outside the test suite).
test("five wrong passwords lock that email for a while, with a clear message", async ({ page }) => {
  const email = `${unique("lock")}@example.com`; // an email nobody else uses: only this key gets blocked
  await page.goto("/auth");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel(/^Password/).fill("wrong-password-123");
  const submit = page.getByRole("button", { name: "Sign in", exact: true }).last();

  for (let attempt = 1; attempt <= 5; attempt++) {
    await submit.click();
    await expect(pageAlert(page)).toContainText(/invalid email or password/i);
  }
  await submit.click(); // the sixth attempt
  await expect(pageAlert(page)).toContainText(/too many attempts/i);
});
