import { COMPARISON, FAQ, SITE, STACK } from "@/content/site";

/**
 * /llms.txt: the landing page's facts as plain Markdown, for AI assistants and
 * answer engines (proposal at llmstxt.org). Built from the same content module
 * as the page, so the two never disagree. No request data is read, so the
 * response is prerendered at build time.
 */
export function GET() {
  const lines = [
    `# ${SITE.name}`,
    "",
    `> ${SITE.definition}`,
    "",
    `- Live demo: ${SITE.url} (guest access, synthetic sample company)`,
    `- Source code: ${SITE.repo} (${SITE.license} license)`,
    "",
    "## How an answer is checked",
    "",
    "1. Search runs on keywords (BM25) and on meaning (embeddings), so everyday wording finds the policy clause.",
    "2. The model sees only the top five matching passages from the company's own policies.",
    "3. Each sentence must cite a passage that exists; an answer with a failed citation is dropped, and the matching policy text is quoted instead.",
    "4. With no supporting passage, the assistant says the policies don't cover the question and offers to send it to HR.",
    "",
    "## Compared with other options",
    "",
    `| | ${COMPARISON.columns.join(" | ")} |`,
    `|---|${COMPARISON.columns.map(() => "---").join("|")}|`,
    ...COMPARISON.rows.map((r) => `| ${r.label} | ${r.values.join(" | ")} |`),
    "",
    "## Frequently asked questions",
    "",
    ...FAQ.flatMap((f) => [`### ${f.q}`, "", f.a, ""]),
    "## Technology",
    "",
    ...STACK.map((s) => `- ${s.term}: ${s.detail}`),
    "",
  ];
  return new Response(lines.join("\n"), {
    headers: { "Content-Type": "text/markdown; charset=utf-8" },
  });
}
