import type { Metadata } from "next";
import { PolicyPulse } from "@/components/PolicyPulse";

// Sign-in screens: useful to visitors, not search results. Crawlers may follow links out.
export const metadata: Metadata = { title: "Create an account", robots: { index: false, follow: true } };

export default function SignUpPage() {
  return <PolicyPulse area="public" screen="signup" />;
}
