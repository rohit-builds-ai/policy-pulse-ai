import type { Metadata } from "next";
import { cookies } from "next/headers";
import { Suspense } from "react";
import { PolicyPulse } from "@/components/PolicyPulse";
import { FAQ, SITE } from "@/content/site";

export const metadata: Metadata = {
  // The layout's default title is the home page's title; repeating it here keeps the template off.
  title: { absolute: SITE.title },
  description: SITE.description,
  alternates: { canonical: "/" },
};

// One script per type. Schema.org accepts @graph, but crawlers and validators
// differ in how deeply they traverse it; separate blocks are read uniformly.
// Everything comes from content/site.ts, the same source as the visible page.
const jsonLd = [
  {
    "@context": "https://schema.org",
    "@type": "WebSite",
    name: SITE.name,
    url: `${SITE.url}/`,
    description: SITE.description,
  },
  {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    name: SITE.name,
    url: `${SITE.url}/`,
    description: SITE.definition,
    applicationCategory: "BusinessApplication",
    applicationSubCategory: "HR policy assistant",
    operatingSystem: "Web",
    isAccessibleForFree: true,
    license: "https://opensource.org/licenses/MIT",
    offers: { "@type": "Offer", price: "0", priceCurrency: "USD" },
    image: `${SITE.url}/og.png`,
  },
  {
    "@context": "https://schema.org",
    "@type": "SoftwareSourceCode",
    name: SITE.name,
    codeRepository: SITE.repo,
    license: "https://opensource.org/licenses/MIT",
    programmingLanguage: ["Python", "TypeScript"],
  },
  {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: FAQ.map((item) => ({
      "@type": "Question",
      name: item.q,
      acceptedAnswer: { "@type": "Answer", text: item.a },
    })),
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
