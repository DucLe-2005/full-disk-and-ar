"use client";

import { SolarDashboard } from "@/components/dashboard/solar-dashboard";
import type { PredictionSource } from "@/types/prediction";

const source: PredictionSource = {
  async loadHistory(params, signal) {
    const response = await fetch(`/api/history?${params}`, { cache: "no-store", signal });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(body.detail ?? `History request failed with ${response.status}`);
    }
    return response.json();
  },
  async loadDetail(id, signal) {
    const response = await fetch(`/api/history/${encodeURIComponent(id)}`, { cache: "no-store", signal });
    if (!response.ok) throw new Error(`Prediction detail request failed with ${response.status}`);
    return response.json();
  }
};

export default function Page() {
  return <SolarDashboard source={source} />;
}
