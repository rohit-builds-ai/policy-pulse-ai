import type { Metadata } from "next";
import { PolicyPulse } from "@/components/PolicyPulse";

// Sign-in screens: useful to visitors, not search results. Crawlers may follow links out.
export const metadata: Metadata = { title: "Create an HR workspace", robots: { index: false, follow: true } };

export default function AdminSignUpPage() {
  return <PolicyPulse area="admin" screen="signup" />;
}
