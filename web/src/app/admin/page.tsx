import type { Metadata } from "next";
import { PolicyPulse } from "@/components/PolicyPulse";

export const metadata: Metadata = { title: "HR dashboard · Policy Pulse" };

export default function AdminPage() {
  return <PolicyPulse area="admin" />;
}
