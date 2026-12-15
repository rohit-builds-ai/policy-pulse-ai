import type { Metadata } from "next";
import { PolicyPulse } from "@/components/PolicyPulse";

export const metadata: Metadata = { title: "Sign in · Policy Pulse" };

export default function LoginPage() {
  return <PolicyPulse area="public" screen="login" />;
}
