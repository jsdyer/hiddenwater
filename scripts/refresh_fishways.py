#!/usr/bin/env python3
"""Download CWF's Canadian Aquatic Barriers Database fishway records."""
import argparse
import csv
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
URL = "https://cabd-web.azurewebsites.net/cabd-api/features/fishways?format=csv"
SOURCE = "https://cwf-fcf.org/en/conserve/fish-passage/aquatic-barrier-database.html"


def species_names(value):
    """CABD encodes its list of species as a PostgreSQL text array in the CSV."""
    if not value or value == "{}":
        return []
    if not value.startswith("{") or not value.endswith("}"):
        raise ValueError("Unexpected CABD species list")
    return next(csv.reader([value[1:-1]], escapechar=chr(92), strict=True))


def refresh(path=None):
    if path:
        raw = Path(path).read_bytes()
    else:
        request = urllib.request.Request(URL, headers={"User-Agent": "CoolCode.ca Hidden Water"})
        with urllib.request.urlopen(request, timeout=90) as response:
            raw = response.read()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    required = {"cabd_id", "province_territory", "province_territory_code", "structure_name_en", "nhn_watershed_name", "fishpass_type", "known_use", "url"}
    if not required.issubset(reader.fieldnames or []):
        raise ValueError("Fishway data is missing required columns")
    records = []
    for row in reader:
        if row["province_territory_code"].lower() == "us":
            continue
        identifier = row["cabd_id"].strip()
        if not identifier or any(c not in '0123456789abcdef-' for c in identifier.lower()):
            raise ValueError("Unexpected fishway identifier")
        records.append({"species": species_names(row["known_use"]), "id": identifier, "name": row["structure_name_en"] or row.get("structure_name_fr") or "Unnamed fishway", "province": row["province_territory"], "province_code": row["province_territory_code"].upper(), "municipality": row.get("municipality", ""), "watershed": row["nhn_watershed_name"], "river": row.get("river_name_en") or row.get("river_name_fr") or "", "type": row["fishpass_type"], "constructed": row.get("year_constructed", ""), "modified": row.get("modified", ""), "latitude": row.get("latitude", ""), "longitude": row.get("longitude", ""), "url": row["url"]})
    if len(records) < 300 or len({r['id'] for r in records}) != len(records):
        raise ValueError("Fishway download is incomplete or contains duplicates")
    target = ROOT / 'web/data/fishways.json'
    payload = {"source": SOURCE, "licence": "https://creativecommons.org/licenses/by-sa/4.0/", "retrieved": datetime.now(timezone.utc).date().isoformat(), "records": records}
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=target.parent, delete=False) as handle:
        json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
        temporary = Path(handle.name)
    temporary.replace(target)
    print(f"Saved {len(records)} Canadian fishways")


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--file', help='Use a downloaded CABD fishway CSV')
    refresh(parser.parse_args().file)
