import type { Metadata } from "next";
import { PolicyPulse } from "@/components/PolicyPulse";

export const metadata: Metadata = { title: "Policy Pulse for HR" };

export default function AdminPage() {
  return <PolicyPulse area="admin" />;
}
