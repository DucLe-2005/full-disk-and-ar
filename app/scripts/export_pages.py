"""Export a complete GitHub Pages forecast snapshot to a new directory."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from tempfile import TemporaryDirectory

from app.api.repositories.prediction_repository import PredictionRepository
from app.core.database import SessionLocal
from app.core.storage import download_object_bytes
from app.services.prediction_service import PredictionService


FORECAST_LIMIT = 24
IMAGE_FIELDS = (
    "full_disk_image_url",
    "heatmap_url",
    "guided_gradcam_url",
    "integrated_gradients_url",
    "deepshap_url",
    "consensus_url",
    "final_hulls_url",
    "actual_flare_overlay_url",
)
SUMMARY_FIELDS = (
    "prediction_id",
    "requested_at",
    "observed_at",
    "is_backfill",
    "timestamp",
    "global_flare_probability",
    "localized_probabilities",
    "predicted_class",
    "full_disk_image_url",
)


def _utc_timestamp(value: str) -> str:
    timestamp = datetime.fromisoformat(value)
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return timestamp.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def _export_forecast(staging: Path, prediction: dict) -> dict:
    prediction_id = prediction["prediction_id"]
    if re.fullmatch(r"[a-zA-Z0-9_-]+", prediction_id) is None:
        raise ValueError(f"Unexpected forecast identifier: {prediction_id!r}")
    prefix = PurePosixPath("forecasts", prediction_id)
    images = staging / prefix / "images"
    images.mkdir(parents=True)
    paths: dict[str, str] = {}

    def copy_image(object_key: str | None) -> str | None:
        if not object_key:
            return None
        if object_key not in paths:
            suffix = PurePosixPath(object_key).suffix.lower()
            if suffix not in {".jpg", ".jpeg", ".png", ".webp", ".avif"}:
                raise ValueError(f"Unsupported forecast image: {object_key!r}")
            digest = hashlib.sha256(object_key.encode()).hexdigest()
            image_name = f"{digest}{suffix}"
            (images / image_name).write_bytes(download_object_bytes(object_key))
            paths[object_key] = (prefix / "images" / image_name).as_posix()
        return paths[object_key]

    for field in IMAGE_FIELDS:
        prediction[field] = copy_image(prediction[field])
    for region in prediction["active_regions"]:
        region["image_path"] = copy_image(region["image_path"])
    for heatmap in prediction["heatmaps"]:
        heatmap["image_path"] = copy_image(heatmap["image_path"])
    for field in ("timestamp", "requested_at", "observed_at"):
        if prediction[field]:
            prediction[field] = _utc_timestamp(prediction[field])

    detail_path = prefix / "result.json"
    _write_json(staging / detail_path, prediction)
    summary = {field: prediction[field] for field in SUMMARY_FIELDS}
    summary.update(detail_path=detail_path.as_posix(), heatmaps=[], active_regions=[])
    return summary


def export_snapshot(service: PredictionService, destination: Path) -> int:
    """Write a complete snapshot and expose it only after all images are present."""
    if destination.exists():
        raise FileExistsError(f"Snapshot destination already exists: {destination}")
    page = service.list_prediction_history(page=1, page_size=FORECAST_LIMIT)
    with TemporaryDirectory(prefix=".forecast-snapshot-", dir=destination.parent) as temporary:
        staging = Path(temporary) / "data"
        staging.mkdir()
        items = [
            _export_forecast(staging, forecast.model_dump(exclude={"raw_active_regions", "jp2_image_url"}))
            for forecast in page.items
        ]
        _write_json(staging / "index.json", {"items": items})
        staging.rename(destination)
    return len(items)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New directory for data/index.json and forecast files")
    args = parser.parse_args()
    with SessionLocal() as session:
        count = export_snapshot(PredictionService(PredictionRepository(session)), args.output)
    print(f"Exported {count} forecasts to {args.output}")


if __name__ == "__main__":
    main()
