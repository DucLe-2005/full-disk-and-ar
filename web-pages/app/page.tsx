"use client";

import { SolarDashboard } from "@/components/dashboard/solar-dashboard";
import { snapshotSource } from "./snapshot-source";

export default function Page() {
  return <SolarDashboard source={snapshotSource} />;
}
