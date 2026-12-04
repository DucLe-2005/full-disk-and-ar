import { parseDate } from "@/lib/formatters";
import type { Prediction, PredictionSource } from "@/types/prediction";

const basePath = process.env.NEXT_PUBLIC_PAGES_BASE_PATH ?? "";

function dataUrl(path: string) {
  const directory = new URL(`${basePath}/data/`, window.location.origin);
  const url = new URL(path, directory);
  if (url.origin !== directory.origin || !url.pathname.startsWith(directory.pathname)) {
    throw new Error("Invalid forecast file path");
  }
  return url.href;
}

function imageUrl(path?: string | null) {
  return path ? dataUrl(path) : path;
}

function resolveImages(prediction: Prediction): Prediction {
  return {
    ...prediction,
    full_disk_image_url: imageUrl(prediction.full_disk_image_url),
    final_hulls_url: imageUrl(prediction.final_hulls_url),
    actual_flare_overlay_url: imageUrl(prediction.actual_flare_overlay_url),
    heatmap_url: imageUrl(prediction.heatmap_url),
    guided_gradcam_url: imageUrl(prediction.guided_gradcam_url),
    integrated_gradients_url: imageUrl(prediction.integrated_gradients_url),
    deepshap_url: imageUrl(prediction.deepshap_url),
    consensus_url: imageUrl(prediction.consensus_url),
    active_regions: prediction.active_regions.map((region) => ({
      ...region,
      image_path: imageUrl(region.image_path)
    })),
    heatmaps: prediction.heatmaps.map((heatmap) => ({
      ...heatmap,
      image_path: dataUrl(heatmap.image_path)
    }))
  };
}

async function readJson<T>(path: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(dataUrl(path), { cache: "no-store", signal });
  if (!response.ok) throw new Error(`Could not load forecast data (${response.status})`);
  return response.json();
}

export const snapshotSource: PredictionSource = {
  async loadHistory(params, signal) {
    const { items } = await readJson<{ items: Prediction[] }>("index.json", signal);
    const page = Number(params.get("page") ?? 1);
    const pageSize = Number(params.get("page_size") ?? 24);
    const start = parseDate(params.get("start_time") ?? "")?.getTime() ?? -Infinity;
    const end = parseDate(params.get("end_time") ?? "")?.getTime() ?? Infinity;
    const filter = params.get("predicted_class");
    const filtered = items.filter((prediction) => {
      const time = parseDate(prediction.requested_at)?.getTime() ?? NaN;
      const predictionClass = prediction.predicted_class === "flare" ? "1" : "0";
      return time >= start && time <= end && (filter === null || filter === predictionClass);
    });
    const offset = (page - 1) * pageSize;
    return {
      items: filtered.slice(offset, offset + pageSize).map(resolveImages),
      total: filtered.length,
      page,
      page_size: pageSize,
      total_pages: Math.max(1, Math.ceil(filtered.length / pageSize))
    };
  },
  async loadDetail(id, signal) {
    return resolveImages(await readJson<Prediction>(`forecasts/${encodeURIComponent(id)}/result.json`, signal));
  }
};
