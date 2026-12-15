import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { ADMIN, EMPLOYEE, PASSWORD, ask, pageFor, settled, upload } from "./helpers";

const EMPLOYEE_VIEWS = { ask: "Ask", questions: "My questions", policies: "Policies" };
const ADMIN_VIEWS = { overview: "Overview", inbox: "Inbox", documents: "Documents", people: "People", settings: "Settings" };
const POLICY = `SABBATICAL POLICY (SYNTHETIC TEST DOCUMENT)

1. ELIGIBILITY
Employees with seven years of service may request a sabbatical of up to eleven weeks. ${"Requests are reviewed by the people team every quarter. ".repeat(8)}`;

const nav = (page: Page, name: string) => page.getByRole("complementary").getByRole("button", { name: new RegExp(`^${name}`) }).click();

test.describe("employee", () => {
  test.use({ storageState: EMPLOYEE });

  test("gets an answer whose source opens in context", async ({ page }) => {
    await page.goto("/");
    await ask(page, "How many weeks of parental leave do I get?");
    await expect(page.getByText("receive 16 weeks of parental leave").first()).toBeVisible();

    const marker = page.getByRole("button", { name: "Open source 1, Leave policy" });
    await marker.click();
    const source = page.getByRole("dialog", { name: "Source" });
    await expect(source.locator("blockquote mark")).toContainText("receive 16 weeks of parental leave");
    const download = page.waitForEvent("download");
    await source.getByRole("link", { name: "Original file" }).click();
    expect((await download).suggestedFilename()).toBe("Leave policy.pdf");
    await page.keyboard.press("Escape");
    await expect(source).toBeHidden();
    await expect(marker).toBeFocused();

    // The answer has its own address and survives a reload.
    await page.reload();
    await expect(page.getByText("receive 16 weeks of parental leave").first()).toBeVisible();
    await page.goBack();
    await expect(page.getByRole("heading", { name: /Good \w+, Sam/ })).toBeVisible();
  });

  test("can delete a question from their history", async ({ page }) => {
    await page.goto("/");
    await ask(page, "How much is the remote work stipend?");
    await nav(page, "My questions");
    await page.getByRole("button", { name: "Delete “How much is the remote work stipend?”" }).first().click();
    await expect(page.getByText("Question deleted")).toBeVisible();
    await page.reload();
    await expect(page.getByRole("heading", { name: "Asked" })).toBeVisible();
    await settled(page);
    await expect(page.getByText("How much is the remote work stipend?")).toHaveCount(0);
  });

  test("reads a policy without downloading it, and sees no admin tools", async ({ page }) => {
    await page.goto("/#policies");
    await page.getByRole("button", { name: /^Employee handbook/ }).click();
    await expect(page.getByRole("dialog", { name: "Employee handbook" }).locator("section").first()).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toHaveCount(0);
    for (const label of Object.values(ADMIN_VIEWS)) {
      await expect(page.getByRole("complementary").getByRole("button", { name: label })).toHaveCount(0);
    }
    await page.goto("/admin#people");
    await expect(page.getByRole("heading", { level: 1, name: "HR sign in" })).toBeVisible();
    await expect(page.getByText("You’re signed in as an employee")).toBeVisible();
  });

  test("is pointed to a person for a sensitive question", async ({ page }) => {
    await page.goto("/");
    await ask(page, "What can I do if my manager is harassing me?");
    await expect(page.getByText("You can talk to a person about this")).toBeVisible();
    await expect(page.getByRole("link", { name: "ada@larkfield.example" })).toBeVisible();
  });

  test("sees when the server cannot be reached", async ({ page }) => {
    await page.route("**/api/**", (route) => route.abort());
    await page.goto("/");
    await expect(page.getByText("Can’t reach the Policy Pulse server")).toBeVisible();
  });

  test("phone: the menu navigates and nothing scrolls sideways", async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 740 });
    await page.goto("/");
    await ask(page, "How many weeks of parental leave do I get?");
    for (const label of Object.values(EMPLOYEE_VIEWS)) {
      await page.getByRole("button", { name: "Open menu" }).click();
      await page.getByRole("dialog").getByRole("button", { name: new RegExp(`^${label}`) }).click();
      await expect(page.getByRole("heading", { level: 1, name: label })).toBeVisible();
      await page.waitForTimeout(300);
      expect(await page.evaluate(() => document.documentElement.scrollWidth), label).toBeLessThanOrEqual(360);
    }
  });

  test("commands and theme work from the keyboard", async ({ page }) => {
    await page.emulateMedia({ colorScheme: "light" });
    await page.goto("/");
    await expect(page.getByLabel("Your question")).toBeVisible();
    await page.keyboard.press("Control+k");
    await page.getByRole("combobox").fill("dark");
    await page.keyboard.press("Enter");
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    await page.reload();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  });

  test("reduced motion turns animation off", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/");
    const name = await page.locator(".animate-rise").first().evaluate((el) => getComputedStyle(el).animationName);
    expect(name).toBe("none");
  });
});

test("a missing answer travels to HR, back, and then helps everyone", async ({ browser }) => {
  const question = "Is there a company gym membership?";
  const sam = await pageFor(browser, EMPLOYEE);
  await sam.goto("/");
  await ask(sam, question);
  await expect(sam.getByText("The policies don’t cover this.")).toBeVisible();
  await expect(sam.getByRole("button", { name: /^Open source/ })).toHaveCount(0);
  await sam.getByRole("button", { name: "Send to HR" }).click();
  await sam.getByLabel(/Anything that would help/).fill("I start at the gym on Monday.");
  await sam.getByRole("dialog").getByRole("button", { name: "Send to HR" }).click();
  await expect(sam.getByText(/^Sent\./)).toBeVisible();

  const ada = await pageFor(browser, ADMIN);
  await ada.goto("/admin#inbox");
  await expect(ada.getByText("I start at the gym on Monday.")).toBeVisible();
  await ada.getByLabel("Reply to Sam Reyes").fill("Yes. We pay up to $40 a month. Enjoy Monday!");
  await ada.getByLabel(/Also publish an answer/).check();
  await ada.getByLabel("Public answer").fill("Yes. The company pays up to $40 a month.");
  await ada.getByRole("button", { name: "Send and publish" }).click();
  await expect(ada.getByText("Nobody is waiting")).toBeVisible();

  await sam.goto("/#questions");
  await expect(sam.getByText("Enjoy Monday!")).toBeVisible();
  await expect(sam.getByText("New reply")).toBeVisible();
  await nav(sam, "Ask");
  await ask(sam, "Do we have a gym membership?");
  await expect(sam.getByText("The company pays up to $40 a month.").first()).toBeVisible();
  await expect(sam.getByText("Answer from HR")).toBeVisible();
  await expect(sam.getByText("Enjoy Monday!")).toHaveCount(0);
});

test.describe("admin", () => {
  test.use({ storageState: ADMIN });

  test("an uploaded document answers at once, can be replaced, and stops when deleted", async ({ page }) => {
    const question = "How many weeks of sabbatical may employees request?";
    await page.goto("/admin#documents");
    await upload(page, "sabbatical_policy.txt", POLICY);
    await expect(page.getByText("1 document added and ready")).toBeVisible();
    await page.goto("/#ask");
    await ask(page, question);
    await expect(page.getByText("up to eleven weeks").first()).toBeVisible();

    await page.goto("/admin#documents");
    await page.getByRole("button", { name: /^Sabbatical policy/ }).click();
    await page
      .getByLabel("Choose the new version")
      .setInputFiles({ name: "v2.txt", mimeType: "text/plain", buffer: Buffer.from(POLICY.replace("eleven", "thirteen")) });
    await expect(page.getByText("Sabbatical policy replaced")).toBeVisible();
    await page.goto("/#ask");
    await ask(page, question);
    await expect(page.getByText("up to thirteen weeks").first()).toBeVisible();

    await page.goto("/admin#documents");
    await page.getByRole("button", { name: "Delete Sabbatical policy" }).click();
    await page.getByRole("button", { name: "Delete document" }).click();
    await expect(page.getByRole("button", { name: "Delete Sabbatical policy" })).toHaveCount(0);
    await page.goto("/#ask");
    await ask(page, question);
    await expect(page.getByText("The policies don’t cover this.")).toBeVisible();
  });

  test("a large file passes through the web server whole", async ({ page }) => {
    await page.goto("/admin#documents");
    // Padding the reader skips keeps this quick: the point is the transfer, not the text.
    await upload(page, "large_policy.txt", Buffer.concat([Buffer.from(POLICY), Buffer.alloc(15 * 1024 * 1024, "\n"), Buffer.from("The last line survives the trip.")]));
    await expect(page.getByText("1 document added and ready")).toBeVisible({ timeout: 60_000 });
    await page.getByRole("button", { name: /^Large policy/ }).click();
    await expect(page.getByRole("dialog").getByText("The last line survives the trip.")).toBeVisible();
    await page.keyboard.press("Escape");
    await page.getByRole("button", { name: "Delete Large policy" }).click();
    await page.getByRole("button", { name: "Delete document" }).click();
    await expect(page.getByRole("button", { name: "Delete Large policy" })).toHaveCount(0);
  });

  test("rejected files explain why", async ({ page }) => {
    await page.goto("/admin#documents");
    await upload(page, "notes.txt", "too short");
    await expect(page.getByText("1 file not added")).toBeVisible();
    await expect(page.getByText(/characters of text were found/)).toBeVisible();
  });

  test("an unanswered question shows up without a name and can be answered", async ({ page, browser }) => {
    const sam = await pageFor(browser, EMPLOYEE);
    await sam.goto("/");
    await ask(sam, "Can I bring my iguana to the office?");
    await page.goto("/admin#overview");
    const gap = page.getByRole("listitem").filter({ hasText: "Can I bring my iguana to the office?" });
    await expect(gap).toBeVisible();
    await expect(page.getByRole("main")).not.toContainText("Sam");
    await gap.getByRole("button", { name: "Write an answer" }).click();
    await page.getByLabel("Answer", { exact: true }).fill("No pets at the office, iguanas included.");
    await page.getByRole("button", { name: "Publish to everyone" }).click();
    await expect(gap).toHaveCount(0);
    await ask(sam, "Can I bring my iguana to the office?");
    await expect(sam.getByText("iguanas included").first()).toBeVisible();
  });

  test("the chart can be read with the keyboard", async ({ page }) => {
    await page.goto("/admin#overview");
    await page.getByRole("group", { name: /Questions per day/ }).focus();
    await expect(page.getByRole("status").filter({ hasText: /\d+ answered, \d+ not covered/ })).toHaveCount(1);
    await page.keyboard.press("ArrowLeft");
    await expect(page.getByRole("status").filter({ hasText: "0 answered, 0 not covered" })).toHaveCount(1);
  });

  test("the quality test starts empty, then shows measured results", async ({ page }) => {
    await page.goto("/admin#settings");
    await page.getByText("Answer quality test").click();
    await expect(page.getByText("Not evaluated yet")).toBeVisible();
    await page.getByRole("button", { name: "Run quality test" }).click();
    await expect(page.getByRole("rowheader", { name: "Combined + rerank" })).toBeVisible({ timeout: 60_000 });
    await page.getByLabel("Failures only").check();
    await expect(page.getByText("Missed a fact or the right source")).toBeVisible();
  });

  test("phone: admin screens do not scroll sideways", async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 740 });
    for (const [view, label] of Object.entries(ADMIN_VIEWS)) {
      await page.goto(`/admin#${view}`);
      await expect(page.getByRole("heading", { level: 1, name: label })).toBeVisible();
      await settled(page);
      expect(await page.evaluate(() => document.documentElement.scrollWidth), view).toBeLessThanOrEqual(360);
    }
  });
});

test("signing out, a wrong password, signing in, and losing access", async ({ page, browser }) => {
  const ada = await pageFor(browser, ADMIN);
  await ada.goto("/admin#people");
  await ada.getByRole("button", { name: "Invite people" }).click();
  await ada.getByLabel("Email addresses").fill("lee@larkfield.example");
  await ada.getByRole("button", { name: "Create link" }).click();
  const link = await ada.getByLabel("Link for lee@larkfield.example", { exact: true }).inputValue();
  await ada.getByRole("button", { name: "Done" }).click();

  await page.goto(link);
  await page.getByLabel("Your name").fill("Lee Park");
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await page.goto(link);
  await page.reload();
  await expect(page.getByRole("heading", { name: "This link doesn’t work" })).toBeVisible();
  await page.getByRole("button", { name: "Go to sign in" }).click();

  await page.getByLabel("Work email").fill("lee@larkfield.example");
  await page.getByLabel("Password").fill("not the password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("don’t match an active account")).toBeVisible();
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: /Good \w+, Lee/ })).toBeVisible();

  await ada.reload();
  await ada.getByRole("button", { name: "Remove access for Lee Park" }).click();
  await expect(ada.getByText("Lee Park can no longer sign in")).toBeVisible();
  await page.getByLabel("Your question").fill("How much leave do I get?");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
});

test("Google: strangers are refused, cancelling is explained, invited people walk in", async ({ page, browser }) => {
  const ada = await pageFor(browser, ADMIN);
  const google = page.getByRole("button", { name: "Continue with Google" });
  const choose = async (name: string) => {
    await google.click();
    await page.getByRole("link", { name }).click();
  };
  await page.goto("/");
  await choose("A Stranger");
  await expect(page.getByText("That Google account doesn’t have access here")).toBeVisible();
  expect(new URL(page.url()).search).toBe("");
  await choose("Cancel");
  await expect(page.getByText("You closed Google’s page before finishing")).toBeVisible();

  await ada.goto("/admin#people");
  await ada.getByRole("button", { name: "Invite people" }).click();
  await ada.getByLabel("Email addresses").fill("priya@larkfield.example");
  await ada.getByRole("button", { name: "Create link" }).click();
  const link = await ada.getByLabel("Link for priya@larkfield.example", { exact: true }).inputValue();

  // The invitation belongs to Priya's address, whichever account is picked.
  await page.goto(link);
  await choose("A Stranger");
  await expect(page.getByText("That isn’t the Google account HR has for you")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Join Larkfield" })).toBeVisible();
  await choose("Priya Nair");
  await expect(page.getByRole("heading", { name: /Good \w+, Priya/ })).toBeVisible();
  await page.getByRole("button", { name: "Sign out" }).click();
  await choose("Priya Nair");
  await expect(page.getByRole("heading", { name: /Good \w+, Priya/ })).toBeVisible();
  await ada.reload();
  await expect(ada.getByText("uses Google")).toBeVisible();
});

for (const colorScheme of ["light", "dark"] as const) {
  test(`no WCAG A/AA violations (${colorScheme})`, async ({ browser }) => {
    const open = async (storageState?: string) =>
      (await browser.newContext({ storageState, colorScheme, reducedMotion: "reduce" })).newPage();
    const check = async (page: Page, label: string) => {
      const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
      expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(", ")}`), label).toEqual([]);
    };
    const visitor = await open();
    await visitor.goto("/");
    await expect(visitor.getByRole("heading", { name: "Sign in" })).toBeVisible();
    await check(visitor, "sign in");

    const page = await open(ADMIN);
    for (const [view, label] of [
      ...Object.entries(EMPLOYEE_VIEWS).map(([v, l]) => [`/#${v}`, l]),
      ...Object.entries(ADMIN_VIEWS).map(([v, l]) => [`/admin#${v}`, l]),
    ]) {
      await page.goto(view);
      await expect(page.getByRole("heading", { level: 1, name: label })).toBeVisible();
      await settled(page);
      await check(page, view);
    }
    await page.goto("/#ask");
    await ask(page, "How much is the remote work stipend?");
    await check(page, "answer");
    await page.getByRole("button", { name: /^Open source 1/ }).click();
    await expect(page.locator("blockquote")).toBeVisible();
    await check(page, "source");
    await page.keyboard.press("Escape");
    await ask(page, "What is the CEO's salary?");
    await check(page, "declined");
    await page.getByRole("button", { name: "Send to HR" }).click();
    await check(page, "send to HR");
  });
}
