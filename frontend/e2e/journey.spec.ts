import { expect, test } from "@playwright/test";
import { makePdf, register, ROLE_SKILLS, signIn, unique } from "./helpers";

// One company, one student, one role. The tests run in order and share these.
const company = { name: unique("E2E Company"), email: `${unique("e2e-co")}@example.com` };
const student = { name: unique("E2E Student"), email: `${unique("e2e-st")}@example.com` };
const roleTitle = unique("E2E Backend Intern");

test.describe.serial("whole journey", () => {
  test("company posts a role, student applies, company shortlists", async ({ browser }) => {
    // 1. The company registers and posts a role. ROLE_SKILLS[0] is core, the others secondary.
    const co = await browser.newContext();
    const coPage = await co.newPage();
    await register(coPage, "company", company.name, company.email);
    await coPage.getByRole("button", { name: "New role" }).click();
    await coPage.getByLabel("Title", { exact: true }).fill(roleTitle);
    await coPage.getByLabel("Description").fill("Build and test backend services.");
    for (const [i, skill] of ROLE_SKILLS.entries()) {
      if (i > 0) await coPage.getByRole("button", { name: "Add skill" }).click();
      await coPage.getByLabel(`Skill ${i + 1}`, { exact: true }).fill(skill);
    }
    await coPage.getByRole("button", { name: "Post role" }).click();
    await expect(coPage.getByRole("button", { name: new RegExp(roleTitle) })).toBeVisible();

    // 2. The student registers, adds the first two skills only, and uploads a resume.
    const st = await browser.newContext();
    const stPage = await st.newPage();
    await register(stPage, "student", student.name, student.email);
    await stPage.getByRole("link", { name: /Resume & Skills/ }).first().click();
    await stPage.getByLabel("Skills to add, separated by commas").fill(ROLE_SKILLS.slice(0, 2).join(", "));
    await stPage.getByRole("button", { name: "Add", exact: true }).click();
    await expect(stPage.getByRole("listitem").filter({ hasText: ROLE_SKILLS[0] }).first()).toBeVisible();
    await stPage.locator('input[type="file"]').setInputFiles({
      name: "resume.pdf",
      mimeType: "application/pdf",
      buffer: makePdf(`${student.name} Skills ${ROLE_SKILLS.slice(0, 2).join(" ")}`),
    });
    await expect(stPage.getByText("resume.pdf")).toBeVisible();

    // 3. The student sees the role with a score and a gap plan, and applies.
    await stPage.getByRole("link", { name: "Internships" }).first().click();
    await stPage.getByRole("button", { name: new RegExp(roleTitle) }).click();
    await expect(stPage.getByText(/Skill match \(decides the tier\)/)).toBeVisible();
    await stPage.getByRole("button", { name: "Show a plan" }).click();
    // The plan lists the one skill the student is missing, as step 1.
    await expect(stPage.getByText(new RegExp(`1\\.\\s*${ROLE_SKILLS[2]}`))).toBeVisible();
    await stPage.getByRole("button", { name: "Apply to this role" }).click();
    await expect(stPage.getByText("Your application:")).toContainText("applied");

    // 4. The company sees the applicant WITHOUT an email address, opens the resume, and shortlists.
    await coPage.reload();
    await coPage.getByRole("button", { name: new RegExp(roleTitle) }).click();
    await expect(coPage.getByText(student.name)).toBeVisible();
    await expect(coPage.locator("body")).not.toContainText(student.email);
    const download = coPage.waitForEvent("download");
    await coPage.getByRole("button", { name: "Resume" }).click();
    expect((await download).suggestedFilename()).toMatch(/^resume-application-\d+\.pdf$/);
    await coPage.getByRole("button", { name: "Shortlist" }).click();
    // Look inside this applicant's card: the status filter also contains an <option> named "shortlisted".
    await expect(
      coPage.getByRole("listitem").filter({ hasText: student.name }).getByText("shortlisted", { exact: true }),
    ).toBeVisible();

    // 5. The student sees the new status after a reload.
    await stPage.reload();
    await stPage.getByRole("button", { name: new RegExp(roleTitle) }).click();
    await expect(stPage.getByText("Your application:")).toContainText("shortlisted");

    await co.close();
    await st.close();
  });

  test("a gap-plan link that is not http(s) is never clickable", async ({ page }) => {
    // The sandbox stub serves a javascript: URL on purpose. Against your real backend there is none,
    // so this test only asserts that no link on the page uses a non-http(s) scheme.
    await signIn(page, student.email);
    await page.getByRole("button", { name: new RegExp(roleTitle) }).click();
    const button = page.getByRole("button", { name: "Show a plan" });
    if (await button.count()) await button.click();
    const hrefs = await page.locator("a[href]").evaluateAll((els) => els.map((e) => e.getAttribute("href") ?? ""));
    expect(hrefs.filter((h) => /^\s*(javascript|data|vbscript):/i.test(h))).toEqual([]);
  });

  test("the student can withdraw", async ({ page }) => {
    await signIn(page, student.email);
    await page.getByRole("button", { name: new RegExp(roleTitle) }).click();
    page.once("dialog", (d) => d.accept());
    await page.getByRole("button", { name: "Withdraw" }).click();
    await expect(page.getByText("Your application:")).toContainText("withdrawn");
  });
});
