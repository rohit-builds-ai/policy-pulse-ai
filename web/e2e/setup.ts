/** First run: the assistant sets the workspace up, an employee joins, and both sessions are kept. */
import path from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect, test as setup, type Page } from "@playwright/test";
import { ADMIN, EMPLOYEE, PASSWORD, STARTER_QUESTIONS } from "./helpers";

const POLICY = `Brightwater Foods - Leave Policy
Next review: 1 March 2031

1. ANNUAL LEAVE
1.1 Employees receive 24 days of annual leave each year.
1.2 Unused annual leave cannot be carried over to the next year.

2. QUESTIONS
2.1 Write to people@brightwater.example with any question about leave or this policy.
`;

async function check(page: Page, shot?: string) {
  for (const colorScheme of ["dark", "light"] as const) {
    await page.evaluate((theme) => (document.documentElement.dataset.theme = theme), colorScheme);
    await page.waitForTimeout(400); // let colours and entrances settle
    const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
    expect(violations.map((v) => `${v.id}: ${v.nodes[0].html}`)).toEqual([]);
  }
  if (shot && process.env.SCREENSHOTS) await page.screenshot({ path: path.resolve(__dirname, "../../docs/assets", shot) });
  const size = page.viewportSize()!;
  await page.setViewportSize({ width: 360, height: 740 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
  await page.setViewportSize(size);
}

setup("the assistant sets up the workspace, and an employee joins", async ({ page, browser }) => {
  setup.setTimeout(120_000);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await page.getByLabel("Work email").fill("ada.osei@larkfield.example");
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Start setup" }).click();

  // It reads the policy, tests itself, and shows where each fact came from.
  await expect(page.getByText("Drop your policies here")).toBeVisible();
  await check(page, "13-setup-start.png");
  await page.getByLabel("Choose policies").setInputFiles([
    { name: "Leave policy.txt", mimeType: "text/plain", buffer: Buffer.from(POLICY) },
    { name: "blank.txt", mimeType: "text/plain", buffer: Buffer.from("too short") },
  ]);
  await expect(page.getByText("1 file couldn’t be used")).toBeVisible();
  await expect(page.getByText("Tested myself on common questions")).toBeVisible();
  await expect(page.locator("mark", { hasText: "Brightwater Foods" })).toBeVisible();
  await expect(page.locator("mark", { hasText: "people@brightwater.example" })).toBeVisible();
  await expect(page.getByText("Ada Osei")).toBeVisible();
  await check(page, "14-setup-plan.png");

  // It answers from the policies, and takes corrections by message or in the form.
  const message = page.getByLabel("Message the assistant");
  await message.fill("How many days of annual leave do I get?");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("log").locator("blockquote", { hasText: "24 days" })).toBeVisible();
  await message.fill("call us Larkfield");
  await page.keyboard.press("Enter");
  await expect(page.locator("form").getByText("Larkfield", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Change hr contact" }).click();
  await page.getByLabel("HR contact").fill("ada@larkfield.example");
  await page.getByRole("button", { name: "Looks right, set it up" }).click();

  // A missing answer is written once, then checked by asking again.
  const gap = "How long is the probation period?";
  await page.getByRole("button", { name: /^Show \d+ more/ }).click();
  await page.getByRole("button", { name: gap, exact: true }).click();
  await page.getByLabel(`Answer to “${gap}”`).fill("The probation period is three months.");
  await check(page, "15-setup-gaps.png");
  await page.getByRole("button", { name: "Publish answer" }).click();
  await expect(page.getByText("Published your answer and checked it")).toBeVisible();

  // Leaving keeps everything.
  await page.getByRole("button", { name: "Finish later" }).click();
  await expect(page.getByRole("heading", { name: /Good \w+, Ada/ })).toBeVisible();
  await page.getByRole("button", { name: "Overview", exact: true }).click();
  await page.getByRole("button", { name: "Continue setup" }).click();
  await page.getByRole("button", { name: "Continue", exact: true }).click();

  await message.fill("Please add Sam <sam@larkfield.example>");
  await page.keyboard.press("Enter");
  await page.getByRole("button", { name: "Create 1 link" }).click();
  const link = await page.getByLabel("sam@larkfield.example", { exact: true }).inputValue();
  await check(page);
  await page.getByRole("button", { name: "I’ve copied them" }).click();
  await page.getByRole("button", { name: "Open your workspace" }).click();
  await expect(page.getByRole("heading", { name: /Good \w+, Ada/ })).toBeVisible();
  await page.context().storageState({ path: ADMIN });

  // The other tests start from the sample policies alone.
  const headers = { "Sec-Fetch-Site": "same-origin" };
  const documents = await (await page.request.get("/api/documents")).json();
  for (const d of documents.items) await page.request.delete(`/api/documents/${d.id}`, { headers });
  expect((await page.request.post("/api/assistant/samples", { headers })).ok()).toBe(true);
  const workspace = { name: "Larkfield", hr_contact: "ada@larkfield.example", suggestions: STARTER_QUESTIONS, suggestions_own: false };
  expect((await page.request.put("/api/workspace", { headers, data: workspace })).ok()).toBe(true);

  const visitor = await (await browser.newContext()).newPage();
  await visitor.goto(link);
  await expect(visitor.getByRole("heading", { name: "Join Larkfield" })).toBeVisible();
  await visitor.getByLabel("Your name").fill("Sam Reyes");
  await visitor.getByLabel("Password").fill(PASSWORD);
  await visitor.getByRole("button", { name: "Create account" }).click();
  await expect(visitor.getByRole("heading", { name: /Good \w+, Sam/ })).toBeVisible();
  await visitor.context().storageState({ path: EMPLOYEE });
  await visitor.context().close();
});
