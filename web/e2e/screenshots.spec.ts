/**
 * Captures README images from the running app: SCREENSHOTS=1 npm run e2e -- screenshots
 * The company, people and questions are fictional and created by this script.
 */
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { ADMIN, EMPLOYEE, ask, settled } from "./helpers";

test.skip(!process.env.SCREENSHOTS, "only runs when refreshing the README images");

test("capture", async ({ browser }) => {
  test.setTimeout(120_000);
  const open = async (storageState?: string, colorScheme: "light" | "dark" = "light", viewport = { width: 1440, height: 900 }) =>
    (await browser.newContext({ storageState, colorScheme, viewport, reducedMotion: "reduce" })).newPage();
  const shot = async (page: Page, name: string) => {
    await settled(page);
    await page.screenshot({ path: path.resolve(__dirname, "../../docs/assets", name) });
  };

  const visitor = await open();
  await visitor.goto("/");
  await expect(visitor.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await shot(visitor, "01-sign-in.png");

  const sam = await open(EMPLOYEE);
  await sam.goto("/");
  for (const q of ["When do I need a doctor's note?", "Can I carry over unused vacation days?", "Is there a company gym membership?"]) await ask(sam, q);
  await sam.goto("/#ask");
  await shot(sam, "02-ask.png");
  await ask(sam, "How many weeks of parental leave do I get?");
  await shot(sam, "03-answer.png");
  await sam.getByRole("button", { name: /^Open source 1/ }).click();
  await expect(sam.locator("blockquote mark")).toBeVisible();
  await shot(sam, "04-source.png");
  await sam.keyboard.press("Escape");
  await ask(sam, "Is there a company gym membership?");
  await shot(sam, "05-not-covered.png");
  await sam.getByRole("button", { name: "Send to HR" }).click();
  await sam.getByRole("dialog").getByRole("button", { name: "Send to HR" }).click();
  await expect(sam.getByText(/^Sent\./)).toBeVisible();
  await sam.goto("/#policies");
  await shot(sam, "06-policies.png");

  const ada = await open(ADMIN);
  for (const [view, name] of [
    ["overview", "07-overview.png"],
    ["inbox", "08-inbox.png"],
    ["documents", "09-documents.png"],
    ["people", "10-people.png"],
  ]) {
    await ada.goto(`/admin#${view}`);
    await shot(ada, name);
  }

  const dark = await open(ADMIN, "dark");
  await dark.goto("/admin#settings");
  await shot(dark, "11-settings-dark.png");
  const phone = await open(EMPLOYEE, "dark", { width: 390, height: 844 });
  await phone.goto("/");
  await ask(phone, "How many weeks of parental leave do I get?");
  await shot(phone, "12-phone-dark.png");
});
