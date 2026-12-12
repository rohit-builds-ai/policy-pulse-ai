import path from "node:path";
import { expect, type Browser, type Page } from "@playwright/test";

export const PASSWORD = "correct horse battery";
export const ADMIN = path.join(__dirname, "../test-results/.auth/admin.json");
export const EMPLOYEE = path.join(__dirname, "../test-results/.auth/employee.json");

export async function ask(page: Page, question: string) {
  await page.getByLabel("Your question").fill(question);
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: question })).toBeVisible();
}

export async function pageFor(browser: Browser, storageState: string) {
  return (await browser.newContext({ storageState })).newPage();
}

export const upload = (page: Page, name: string, body: string | Buffer) =>
  page.getByLabel("Choose documents").setInputFiles({ name, mimeType: "text/plain", buffer: Buffer.from(body) });

/** Wait until nothing on the page is still loading. */
export async function settled(page: Page) {
  await expect(page.locator("main").first()).toBeVisible();
  await page.waitForTimeout(150);
  await expect(page.getByRole("status").filter({ hasText: /^(Loading|Opening)/ })).toHaveCount(0);
}

/** What the app suggests while only the sample policies are loaded. */
export const STARTER_QUESTIONS = [
  "How many weeks of parental leave do I get?",
  "Can I carry over unused vacation days?",
  "How much is the remote work stipend?",
  "When do I need a doctor's note?",
];
