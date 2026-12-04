#!/bin/sh
set -eu

case "${1:-}" in
    --dev) mode=dev ;;
    "") mode=prod ;;
    *) echo "Usage: $0 [--dev]" >&2; exit 2 ;;
esac

stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
trap 'exit 1' HUP INT TERM

slots=$(python3 - <<'PY'
from datetime import datetime, timedelta, timezone

hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
for hours_ago in (0, 3, 1):
    print((hour - timedelta(hours=hours_ago)).isoformat().replace("+00:00", "Z"))
PY
)
set -- $slots
slot=$1
backfill_start=$2
backfill_end=$3
compose() {
    if [ "$mode" = dev ]; then
        docker compose -f docker-compose.yml -f docker-compose.dev.yml "$@"
    else
        docker compose -f docker-compose.prod.yml "$@"
    fi
}

if ! compose exec -T solar-events-api python daily_scraper.py; then
    echo "Solar events refresh failed for $slot" >&2
fi

forecast_status=0
compose run --no-deps --pull never --rm -T predictor \
    --hour "$slot" --attempts 3 --allow-missing-magnetograms || forecast_status=$?
compose run --no-deps --pull never --rm -T predictor \
    --start-time "$backfill_start" --end-time "$backfill_end" \
    --allow-missing-magnetograms || forecast_status=$?

compose run --no-deps --pull never --rm -T \
    --user "$(id -u):$(id -g)" --volume "$stage:/snapshot" --entrypoint python \
    api -m app.scripts.export_pages --output /snapshot/data
python3 deploy/pages/publish.py --data "$stage/data"
exit "$forecast_status"
