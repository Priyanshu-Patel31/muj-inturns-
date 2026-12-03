import { expect, type Page } from "@playwright/test";

export const PASSWORD = "correct-horse-battery";

// Skill names must exist in the backend skill list (backend/app/skills/seed.py). Override with E2E_SKILLS="A,B,C".
// ROLE_SKILLS[0] is core, the rest are secondary. The student gets the first two, so the third is "missing"
// and the gap plan has something to show.
export const ROLE_SKILLS = (process.env.E2E_SKILLS ?? "Python,SQL,Java").split(",").map((s) => s.trim());

export const unique = (prefix: string) => `${prefix}-${Date.now()}-${Math.floor(Math.random() * 1e6)}`;

/** A tiny valid PDF whose text layer contains `text`. Built in code so no binary fixture is needed. */
export function makePdf(text: string): Buffer {
  const stream = `BT /F1 12 Tf 72 720 Td (${text.replace(/[()\\]/g, "")}) Tj ET`;
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
    `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`,
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
  ];
  let pdf = "%PDF-1.4\n";
  const offsets: number[] = [];
  objects.forEach((body, i) => {
    offsets.push(pdf.length);
    pdf += `${i + 1} 0 obj\n${body}\nendobj\n`;
  });
  const xref = pdf.length;
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  for (const o of offsets) pdf += `${String(o).padStart(10, "0")} 00000 n \n`;
  pdf += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(pdf, "latin1");
}

export async function register(page: Page, who: "student" | "company", name: string, email: string) {
  await page.goto("/auth");
  await page.getByRole("button", { name: "Create an account" }).click();
  await page.getByRole("tab", { name: who === "student" ? "Student" : "Company" }).click();
  await page.getByLabel(who === "student" ? "Full name" : "Company name").fill(name);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel(/^Password/).fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(who === "student" ? /\/internships/ : /\/recruiter/);
}

export async function signIn(page: Page, email: string) {
  await page.goto("/auth");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel(/^Password/).fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in", exact: true }).last().click();
}

/** The message box on the page. Next.js adds its own hidden role="alert" element, so exclude it. */
export const pageAlert = (page: Page) => page.locator('[role="alert"]:not(#__next-route-announcer__)');
