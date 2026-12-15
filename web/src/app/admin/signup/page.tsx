import type { Metadata } from "next";
import { PolicyPulse } from "@/components/PolicyPulse";

export const metadata: Metadata = { title: "Create an HR workspace · Policy Pulse" };

export default function AdminSignUpPage() {
  return <PolicyPulse area="admin" screen="signup" />;
}
