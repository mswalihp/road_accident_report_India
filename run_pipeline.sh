#!/usr/bin/env bash
# Usage: ./run_pipeline.sh data/raw/road_accidents_in_india_2024.pdf 2024
set -euo pipefail
PDF=$1; ED=$2
python3 scripts/extract_annexures.py "$PDF" "$ED" data/interim
python3 scripts/extract_national.py  "$PDF" "$ED" data/interim
python3 scripts/repair.py data/interim/annexures_long_${ED}.csv data/interim/row_tokens_${ED}.csv \
        data/interim/annexures_long_${ED}_repaired.csv data/validation/repairs_${ED}.csv
python3 scripts/validate.py data/interim/annexures_long_${ED}_repaired.csv data/validation
python3 scripts/build_processed.py "$ED"
python3 scripts/derive_indicators.py
python3 scripts/build_dashboard_data.py
