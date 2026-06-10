"""Scrape UN job listings from unjobs.org by theme."""
from __future__ import annotations

import re
import time
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from loguru import logger

BASE = "https://unjobs.org"

# Themes to scrape — add/remove as needed
THEMES = [
    "artificial-intelligence",
    "machine-learning",
    "data-science",
    "data-analysis",
    "digital-transformation",
    "technology",
]

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; UN-AI-Jobs-Scraper/1.0; "
        "research use; contact pamela.bayona@graduateinstitute.ch)"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

_VACANCY_RE = re.compile(r"/vacancies/(\d+)")


def _get(url: str, retries: int = 3, delay: float = 3.0) -> requests.Response | None:
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers=_HEADERS, timeout=20)
            if resp.status_code == 200:
                return resp
            logger.warning(f"HTTP {resp.status_code} for {url}")
        except requests.RequestException as exc:
            logger.warning(f"Request error ({attempt+1}/{retries}): {exc}")
        time.sleep(delay * (attempt + 1))
    return None


def scrape_theme_listings(theme: str) -> list[dict]:
    """Return list of {vacancy_id, url, title, organization, updated, themes} dicts."""
    jobs: list[dict] = []
    page = 1
    while True:
        url = f"{BASE}/themes/{theme}" if page == 1 else f"{BASE}/themes/{theme}/{page}"
        logger.info(f"Listing page: {url}")
        resp = _get(url)
        if resp is None:
            break

        soup = BeautifulSoup(resp.text, "html.parser")
        found = 0

        for div in soup.select("div.job"):
            a = div.find("a", href=_VACANCY_RE)
            if not a:
                continue
            m = _VACANCY_RE.search(a["href"])
            if not m:
                continue
            vacancy_id = m.group(1)
            title = a.get_text(strip=True)

            # Org is a bare text node inside div.job, after the description <span>
            # and before the "Updated:" text. Walk direct children as strings.
            from bs4 import NavigableString
            org = ""
            updated = ""
            for child in div.children:
                if isinstance(child, NavigableString):
                    text = str(child).strip()
                    if not text:
                        continue
                    m2 = re.search(r"Updated:\s*([\dT:\-Z]+)", text)
                    if m2:
                        updated = m2.group(1)
                    elif not org:
                        org = text[:120]
                elif hasattr(child, "name"):
                    if child.name == "time":
                        dt = child.get("datetime", "")
                        if dt and not updated:
                            updated = dt

            jobs.append({
                "vacancy_id": vacancy_id,
                "url": urljoin(BASE, f"/vacancies/{vacancy_id}"),
                "title": title,
                "organization": org,
                "updated": updated,
                "themes": [theme],
            })
            found += 1

        if found == 0:
            break

        # Check for next page link
        next_link = soup.find("a", string=re.compile(r"Next"))
        if not next_link:
            break
        page += 1
        time.sleep(1.5)

    logger.info(f"Theme '{theme}': found {len(jobs)} listings")
    return jobs


def scrape_job_detail(vacancy_id: str, url: str) -> dict:
    """Fetch an individual job page and return extracted fields."""
    resp = _get(url)
    if resp is None:
        return {"vacancy_id": vacancy_id, "url": url}

    soup = BeautifulSoup(resp.text, "html.parser")

    # Remove nav/footer noise
    for tag in soup(["nav", "footer", "script", "style"]):
        tag.decompose()

    title = ""
    h1 = soup.find("h1")
    if h1:
        title = h1.get_text(strip=True)

    # Extract structured fields from definition lists or labelled elements
    fields: dict[str, str] = {}
    for row in soup.select("tr, dl dt, .field-label"):
        label = row.get_text(strip=True).lower().rstrip(":")
        sibling = row.find_next_sibling()
        if sibling:
            fields[label] = sibling.get_text(strip=True)

    # Also try <strong> label → next text pattern
    for strong in soup.find_all("strong"):
        label = strong.get_text(strip=True).lower().rstrip(":")
        val = strong.next_sibling
        if val and isinstance(val, str):
            fields[label] = val.strip()

    def _field(*keys: str) -> str:
        for k in keys:
            for fk, fv in fields.items():
                if k in fk:
                    return fv
        return ""

    # Main description block — grab the largest text block
    description = ""
    for div in soup.find_all(["div", "section", "article"]):
        t = div.get_text(" ", strip=True)
        if len(t) > len(description):
            description = t

    return {
        "vacancy_id": vacancy_id,
        "url": url,
        "title": title or _field("title", "position"),
        "organization": _field("organization", "agency", "employer", "company"),
        "grade": _field("grade", "level", "band"),
        "duty_station": _field("duty station", "location", "duty"),
        "deadline": _field("deadline", "closing", "expiry", "apply by"),
        "description": description[:8000],
    }
