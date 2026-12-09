#!/usr/bin/env bash
# Dated local copy of the CISA KEV catalog and EPSS scores (offline use by tools/risk_priority.py).
# Usage: csbc_fetch_kev_epss.sh [CVE-YYYY-N ...]   (EPSS is fetched only for the CVEs given)
set -euo pipefail
OUT="$(cd "$(dirname "$0")/../.." && pwd)/ops/runtime/threat-data"
KEV_URL="https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
mkdir -p "$OUT"
DATE="$(date -u +%Y-%m-%d)"
curl -fsS --max-time 60 -o "$OUT/kev.json.tmp" "$KEV_URL" && mv "$OUT/kev.json.tmp" "$OUT/kev.json"
echo "$DATE" > "$OUT/fetched.date"
if [ "$#" -gt 0 ]; then
  CVES="$(IFS=,; echo "$*")"
  curl -fsS --max-time 60 -o "$OUT/epss.json.tmp" "https://api.first.org/data/v1/epss?cve=$CVES" \
    && mv "$OUT/epss.json.tmp" "$OUT/epss.json"
fi
echo "fetched $DATE"; ls -l "$OUT"
