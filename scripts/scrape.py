"""Entry point for the scheduled scrape job."""
from __future__ import annotations

import sys
import time
from pathlib import Path

from loguru import logger

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT))

from src.db import get_conn, known_ids, upsert_job
from src.extractor import enrich
from src.scraper import THEMES, scrape_job_detail, scrape_theme_listings


def run() -> None:
    conn = get_conn()
    existing = known_ids(conn)
    logger.info(f"DB has {len(existing)} existing jobs")

    all_listings: dict[str, dict] = {}  # vacancy_id → merged listing dict

    # ── 1. Collect all listing-page results across every theme ────────────────
    for theme in THEMES:
        for listing in scrape_theme_listings(theme):
            vid = listing["vacancy_id"]
            if vid in all_listings:
                all_listings[vid]["themes"] = list(
                    set(all_listings[vid]["themes"]) | set(listing["themes"])
                )
            else:
                all_listings[vid] = listing

    logger.info(f"Total unique vacancies found across themes: {len(all_listings)}")

    new_count = updated_count = skipped = 0

    # ── 2. For each vacancy, fetch detail only if not already in DB ───────────
    for vid, listing in all_listings.items():
        if vid in existing:
            # Still update themes / last_seen without re-fetching detail
            result = upsert_job(conn, {**listing, "vacancy_id": vid})
            conn.commit()
            updated_count += 1
            continue

        logger.info(f"New job {vid}: {listing.get('title', '')[:60]}")
        detail = scrape_job_detail(vid, listing["url"])
        detail["themes"] = listing["themes"]

        # Fall back to listing-level title/org if detail scrape missed them
        if not detail.get("title") and listing.get("title"):
            detail["title"] = listing["title"]
        if not detail.get("organization") and listing.get("organization"):
            detail["organization"] = listing["organization"]

        enrich(detail)
        result = upsert_job(conn, detail)
        conn.commit()
        new_count += 1
        time.sleep(2)  # polite delay between detail fetches

    logger.info(
        f"Done — new: {new_count}, updated: {updated_count}, "
        f"skipped: {skipped} | DB total: {len(existing) + new_count}"
    )
    conn.close()


if __name__ == "__main__":
    run()
