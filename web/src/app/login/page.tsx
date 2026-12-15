import type { Metadata } from "next";
import { PolicyPulse } from "@/components/PolicyPulse";

// Sign-in screens: useful to visitors, not search results. Crawlers may follow links out.
export const metadata: Metadata = { title: "Sign in", robots: { index: false, follow: true } };

export default function LoginPage() {
  return <PolicyPulse area="public" screen="login" />;
}
