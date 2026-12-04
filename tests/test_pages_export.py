from datetime import datetime, timedelta
import json

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.repositories.prediction_repository import PredictionRepository
from app.core.database import Base
from app.scripts import export_pages
from app.services.prediction_service import PredictionService


def test_exports_only_the_latest_24_forecasts_with_saved_images(monkeypatch, tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    downloads = []

    def download(key):
        downloads.append(key)
        return key.encode()

    monkeypatch.setattr(export_pages, "download_object_bytes", download)
    with Session(engine) as session:
        repo = PredictionRepository(session)
        for hour in range(25):
            repo.save_prediction({
                "id": f"forecast-{hour}",
                "requested_at": datetime(2026, 1, 1) + timedelta(hours=hour),
                "global_flare_probability": 0.3,
                "predicted_class": 0,
                "full_disk_image_path": f"{hour}/disk.jpg",
                "heatmaps": [{"method_name": "Final Region Hulls", "image_path": f"{hour}/hulls.png"}],
                "actual_events": {
                    "status": "available",
                    "regions": [{"region_id": "4525", "pix_x": 200, "pix_y": 100}],
                    "overlay_path": f"{hour}/annotated.png",
                },
            })
            if hour == 23:
                export_pages.export_snapshot(PredictionService(repo), tmp_path / "before")
        destination = tmp_path / "data"
        assert export_pages.export_snapshot(PredictionService(repo), destination) == 24

    before = json.loads((tmp_path / "before" / "index.json").read_text())
    assert before["items"][-1]["prediction_id"] == "forecast-0"
    manifest = json.loads((destination / "index.json").read_text())
    assert [item["prediction_id"] for item in manifest["items"]] == [f"forecast-{hour}" for hour in range(24, 0, -1)]
    assert not (destination / "forecasts" / "forecast-0").exists()
    latest = manifest["items"][0]
    assert latest["requested_at"] == "2026-01-02T00:00:00Z"
    detail = json.loads((destination / latest["detail_path"]).read_text())
    assert detail["actual_flare_regions"][0]["region_id"] == "4525"
    assert detail["final_hulls_url"] == detail["actual_flare_overlay_url"]
    assert (destination / detail["final_hulls_url"]).read_bytes() == b"24/annotated.png"
    assert (destination / latest["full_disk_image_url"]).read_bytes() == b"24/disk.jpg"
    assert downloads.count("24/annotated.png") == 1


def test_failed_download_leaves_no_partial_snapshot(monkeypatch, tmp_path):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)

    def download(_):
        raise OSError("MinIO unavailable")

    monkeypatch.setattr(export_pages, "download_object_bytes", download)
    with Session(engine) as session:
        repo = PredictionRepository(session)
        repo.save_prediction({
            "id": "forecast-1",
            "requested_at": datetime(2026, 1, 1),
            "global_flare_probability": 0.1,
            "predicted_class": 0,
            "full_disk_image_path": "disk.jpg",
        })
        destination = tmp_path / "data"
        with pytest.raises(OSError, match="MinIO unavailable"):
            export_pages.export_snapshot(PredictionService(repo), destination)
        assert not destination.exists()
