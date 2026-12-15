import type { Metadata } from "next";
import { PolicyPulse } from "@/components/PolicyPulse";

export const metadata: Metadata = { title: "Create an account · Policy Pulse" };

export default function SignUpPage() {
  return <PolicyPulse area="public" screen="signup" />;
}
