import { expect, test } from "@playwright/test";
import { pageAlert, register, unique } from "./helpers";

test.describe("access control (what the UI shows to the wrong person)", () => {
  test("a signed-out visitor is sent to the sign-in page", async ({ page }) => {
    for (const path of ["/internships", "/resume", "/recruiter"]) {
      await page.goto(path);
      await expect(page).toHaveURL(/\/auth/);
    }
  });

  test("a wrong password shows the server's message and keeps you on the page", async ({ page }) => {
    await page.goto("/auth");
    await page.getByLabel("Email").fill("nobody@example.com");
    await page.getByLabel(/^Password/).fill("not-the-password");
    await page.getByRole("button", { name: "Sign in" }).last().click();
    await expect(pageAlert(page)).toContainText(/invalid email or password/i);
    await expect(page).toHaveURL(/\/auth/);
  });

  test("a short password is rejected before registration", async ({ page }) => {
    await page.goto("/auth");
    await page.getByRole("button", { name: "Create an account" }).click();
    await page.getByLabel("Full name").fill("Short Pass");
    await page.getByLabel("Email").fill(`${unique("short")}@example.com`);
    await page.getByLabel(/^Password/).fill("tooshort");
    await page.getByRole("button", { name: "Create account" }).click();
    await expect(pageAlert(page)).toContainText(/at least 10/i);
  });

  test("a student cannot use the recruiter page, and a company cannot use the student pages", async ({ browser }) => {
    const studentCtx = await browser.newContext();
    const student = await studentCtx.newPage();
    await register(student, "student", "Access Student", `${unique("acc-s")}@example.com`);
    await student.goto("/recruiter");
    await expect(student.getByText(/this page is for company accounts/i)).toBeVisible();

    const companyCtx = await browser.newContext();
    const company = await companyCtx.newPage();
    await register(company, "company", unique("Access Co"), `${unique("acc-c")}@example.com`);
    await company.goto("/internships");
    await expect(company.getByText(/this page is for student accounts/i)).toBeVisible();
    await studentCtx.close();
    await companyCtx.close();
  });

  test("signing out ends the session, and a reload does not bring it back", async ({ page }) => {
    await register(page, "student", "Sign Out", `${unique("out")}@example.com`);
    await page.getByRole("button", { name: "Sign out" }).first().click();
    await expect(page).toHaveURL("/");
    await page.goto("/internships");
    await expect(page).toHaveURL(/\/auth/);
  });
});
