import type { Metadata } from "next";
import { cookies } from "next/headers";
import { Suspense } from "react";
import { PolicyPulse } from "@/components/PolicyPulse";

export const metadata: Metadata = {
  title: "Policy Pulse — Cited HR policy answers, free to self-host",
  description:
    "Employees ask HR policy questions in plain words. Policy Pulse answers only from your policies, quotes the exact lines, or says it doesn’t know.",
  alternates: { canonical: "/" },
};

const faq = [
  {
    q: "Does it make up answers?",
    a: "No. Every sentence must point to a real passage in your policies. If the citations don’t check out, the answer is discarded rather than shown. When nothing supports an answer, Policy Pulse says it doesn’t know and offers to send the question to HR instead of guessing.",
  },
  {
    q: "What files can I upload?",
    a: "PDFs, Word documents and plain text. A setup assistant reads them, finds your company name and HR contact, and tests itself on common questions before anyone else sees the result.",
  },
  {
    q: "How much does it cost to run?",
    a: "You host it yourself. It runs with Docker on your own machine, and the free tiers of Render for the API, Vercel for the web app and Neon for the database are enough for a demo. No AI key is required to use it.",
  },
  {
    q: "Can employees use it without an account?",
    a: "On a public demo, yes: a visitor can ask a question as a guest employee without signing up. Their questions are theirs alone, and anything they ask that the policies don’t cover can be answered by HR and published for everyone.",
  },
  {
    q: "What does it do with a question the policies don’t cover?",
    a: "It says so plainly and sends the question to HR’s inbox. HR’s reply reaches the employee, and when HR publishes it, the next person gets a real answer instead of starting over.",
  },
  {
    q: "Where is the source of an answer?",
    a: "The answer links to the exact page and section it came from, with the quoted passage highlighted, so a person can check the claim in the original document rather than take the summary on trust.",
  },
];

// One script per type. Schema.org accepts @graph, but crawlers and validators
// differ in how deeply they traverse it; separate blocks are read uniformly.
const jsonLd = [
  {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    name: "Policy Pulse",
    description:
      "Cited answers to HR policy questions, quoted from a company’s own documents, with explicit abstention when nothing supports an answer.",
  },
  {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: faq.map((item) => ({
      "@type": "Question",
      name: item.q,
      acceptedAnswer: { "@type": "Answer", text: item.a },
    })),
  },
  {
    "@context": "https://schema.org",
    "@type": "Organization",
    name: "Policy Pulse",
    url: "https://policy-pulse-ai-theta.vercel.app/",
    description: "An open, self-hostable HR policy question answering tool that cites its sources.",
  },
];

/**
 * The employees' app lives here too: signed-in people, guests starting the demo
 * at /#ask and invitation links all need it. It renders the landing page before
 * any data arrives, on the server as well, so the HTML a crawler receives still
 * contains the headline, every section, the worked example and the FAQ.
 */
async function App() {
  // Someone with a session is shown a loading state, not a flash of the landing page.
  const signedIn = (await cookies()).has("pp_session");
  return <PolicyPulse area="public" signedIn={signedIn} />;
}

export default function Page() {
  return (
    <>
      {/* The prerendered shell is the landing page; the cookie check streams in after. */}
      <Suspense fallback={<PolicyPulse area="public" />}>
        <App />
      </Suspense>
      {jsonLd.map((schema, i) => (
        <script
          key={i}
          type="application/ld+json"
          // JSON.stringify of a plain object here; no user input, no script tag risk.
          dangerouslySetInnerHTML={{ __html: JSON.stringify(schema) }}
        />
      ))}
    </>
  );
}
