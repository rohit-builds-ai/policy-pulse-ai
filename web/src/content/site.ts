/**
 * The public site's words, in one place. The landing page, the structured data
 * for search engines and /llms.txt all read from here, so what a crawler or an
 * answer engine reads is what a visitor reads.
 *
 * House rules for this file: every claim is true of the shipped code, no number
 * appears without a source, no em dashes, no filler adverbs.
 */

export const SITE = {
  name: "Policy Pulse",
  url: "https://policy-pulse-ai-theta.vercel.app",
  repo: "https://github.com/rohit-builds-ai/policy-pulse-ai",
  license: "MIT",
  title: "Policy Pulse: HR policy answers with the source line",
  description:
    "Open-source HR policy assistant. Employees ask in plain words and get answers quoted from your own policies, with the page. Questions the policies miss go to HR.",
  /** One sentence an answer engine can lift whole. */
  definition:
    "Policy Pulse is an open-source HR policy assistant: employees ask questions in plain language and get answers drawn only from their company's own policies, with the source line quoted, and questions the policies don't cover go to HR.",
} as const;

export const CAPTERRA = {
  url: "https://www.capterra.com/resources/hr-chatbot-research/",
  label: "Capterra’s survey of 300 US HR workers who use an HR chatbot",
} as const;

export type Faq = { q: string; a: string };

/** Asked the way people type them into a search box or an AI assistant. */
export const FAQ: Faq[] = [
  {
    q: "What is Policy Pulse?",
    a: "Policy Pulse is an open-source HR policy assistant. Employees ask questions in plain language and get answers drawn only from their company’s own policies, with the source line quoted. When the policies don’t cover a question, it says so and routes the question to HR.",
  },
  {
    q: "Can an AI chatbot answer employee handbook questions accurately?",
    a: "It can when it answers only from the handbook and shows its source. Policy Pulse checks that each sentence of an answer cites a real passage from your policies, and it throws out any answer that fails the check. Employees can open any citation and read the original line.",
  },
  {
    q: "What happens when the policy doesn’t cover a question?",
    a: "Policy Pulse tells the employee the policies don’t cover it and offers to send the question to HR. HR’s reply goes back to that employee, and HR can publish it so the next person who asks gets an answer with a source.",
  },
  {
    q: "What files can Policy Pulse read?",
    a: "PDF, Word (.docx) and plain text. Tables in Word files keep their column names, so “Casual leave: 8 days” stays readable. A scanned PDF is a picture of pages with no text in it; upload the original Word file instead.",
  },
  {
    q: "Is Policy Pulse free?",
    a: "Yes. The code is free under the MIT license, and you pay only for hosting. The public demo runs on the free plans of Render, Vercel and Neon. An AI model is optional: without one, Policy Pulse quotes the matching policy text.",
  },
  {
    q: "Where are our policies and employees’ questions stored?",
    a: "In your own database. If you connect an AI model, Policy Pulse sends it the question and the few passages it needs to write the answer. Without a model, nothing leaves your server.",
  },
  {
    q: "Do employees need an account?",
    a: "On a company install, employees sign in with Google or with an email and password from an HR invitation. On the public demo, anyone can try it as a guest employee of a sample company.",
  },
  {
    q: "Does Policy Pulse replace the HR team?",
    a: "No. It answers the questions your policies already settle and passes the rest to HR. HR stays the source of truth: each answer quotes a policy HR uploaded or a reply HR wrote.",
  },
];

/** Side by side with what a team uses today. Kept fair: no row is rigged. */
export const COMPARISON = {
  columns: ["Policy Pulse", "General AI chatbot", "Search in a shared drive"],
  rows: [
    { label: "Answers only from your policies", values: ["Yes", "Not by default", "Yes"] },
    { label: "Understands everyday wording", values: ["Yes", "Yes", "Only the policy’s own words"] },
    { label: "Quotes the line and page", values: ["Yes, on every answer", "Sometimes", "Shows the file, not the line"] },
    { label: "Says when the policy is silent", values: ["Yes", "Often guesses", "Shows no results"] },
    { label: "Sends unanswered questions to HR", values: ["Yes", "No", "No"] },
    { label: "Cost", values: ["Free, open source", "Paid per seat", "Part of your drive"] },
  ],
} as const;

export const STACK: { term: string; detail: string }[] = [
  { term: "Answers", detail: "Groq gpt-oss-120b, with Gemini, Cloudflare, NVIDIA and OpenRouter as backups, then quoting" },
  { term: "Search", detail: "BM25 keyword search fused with Gemini embeddings, vectors cached in PostgreSQL" },
  { term: "Backend", detail: "Python, FastAPI, SQLAlchemy, PostgreSQL on Neon" },
  { term: "Frontend", detail: "Next.js, React, TypeScript, Tailwind CSS" },
  { term: "Sign-in", detail: "Google OpenID Connect with PKCE, passwords, invitation links" },
  { term: "Checks", detail: "Citation validation, prompt-injection screening, rate and size limits" },
  { term: "Quality", detail: "Python and Playwright test suites, an evaluation set, CI on every push" },
  { term: "Delivery", detail: "Docker images, API on Render, web app on Vercel" },
];
