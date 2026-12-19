#!/usr/bin/env python3
"""
One-time seed script to import existing JSON files (data/services.json, data/projects.json,
data/certs.json, data/writing.json) into Supabase tables.

Usage:
    python3 scripts/seed_supabase.py
"""
import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()


def upsert_rows(table: str, rows: list[dict], on_conflict: str | None = None) -> None:
    if not rows:
        return
    headers = {
        "apikey": SUPABASE_SERVICE_KEY,
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates,return=minimal" if on_conflict else "return=minimal",
    }
    params = {"on_conflict": on_conflict} if on_conflict else None
    resp = requests.post(
        f"{SUPABASE_URL}/rest/v1/{table}",
        headers=headers,
        params=params,
        json=rows,
        timeout=15,
    )
    if 200 <= resp.status_code < 300:
        print(f"Seeded {len(rows)} rows into '{table}'.")
    else:
        print(f"Failed seeding '{table}': {resp.status_code} {resp.text}")


def main() -> None:
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        raise SystemExit("Set SUPABASE_URL and SUPABASE_SERVICE_KEY in .env first.")

    services = json.loads((BASE_DIR / "data/services.json").read_text())
    upsert_rows(
        "services",
        [
            {
                "slug": s["id"],
                "title": s["title"],
                "badge": s.get("badge", ""),
                "summary": s.get("summary", ""),
                "deliverables": s.get("deliverables", []),
                "timeline": s.get("timeline", ""),
                "published": True,
                "sort_order": idx,
            }
            for idx, s in enumerate(services)
        ],
        on_conflict="slug",
    )

    projects = json.loads((BASE_DIR / "data/projects.json").read_text())
    upsert_rows(
        "projects",
        [
            {
                "slug": p["id"],
                "title": p["title"],
                "category": p.get("category", "Data Analytics"),
                "featured": bool(p.get("featured", False)),
                "date": p.get("date", ""),
                "summary": p.get("summary", ""),
                "problem": p.get("problem", ""),
                "approach": p.get("approach", ""),
                "result": p.get("result", ""),
                "stack": p.get("stack", []),
                "images": p.get("images", []),
                "files": p.get("files", []),
                "power_bi_embed_url": p.get("powerBiEmbedUrl", ""),
                "video_url": p.get("videoUrl", ""),
                "github": p.get("github", ""),
                "live_url": p.get("liveUrl", ""),
                "published": True,
                "sort_order": idx,
            }
            for idx, p in enumerate(projects)
        ],
        on_conflict="slug",
    )

    certs = json.loads((BASE_DIR / "data/certs.json").read_text())
    upsert_rows(
        "certificates",
        [
            {
                "title": c["title"],
                "issuer": c.get("issuer", ""),
                "date": c.get("date", ""),
                "category": c.get("category", "Analytics & BI"),
                "image_url": c.get("image", ""),
                "credential_url": c.get("credentialUrl", ""),
                "featured": bool(c.get("featured", False)),
                "published": True,
                "sort_order": idx,
            }
            for idx, c in enumerate(certs)
        ],
    )


if __name__ == "__main__":
    main()
