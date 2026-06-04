import asyncio
import json
import urllib.request
from typing import Optional

import database as db

API_BASE = "https://api.delivery.yallago.net"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
    "Referer": "https://delivery.yallago.net/",
}
CONCURRENCY = 10


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read()


async def _aget(url: str) -> bytes:
    return await asyncio.to_thread(_get, url)


def _parse_vendors(data: dict) -> list[dict]:
    vendors = []
    for v in data.get("vendors", []):
        vid = str(v.get("id", ""))
        if not vid:
            continue
        cats = [
            (c.get("nameI18n") or {}).get("values", {}).get("en") or c.get("name", "")
            for c in (v.get("categories") or [])
        ]
        ta = v.get("timeAvailability") or {}
        is_open = 1 if (v.get("working") and ta.get("available") and ta.get("timeAvailable")) else 0
        vendors.append({
            "id": vid,
            "name": v.get("name") or "",
            "category": ", ".join(c for c in cats if c) or None,
            "rating": _float(v.get("rating")),
            "delivery_time": None,
            "min_order": None,
            "is_open": is_open,
            "url": f"https://delivery.yallago.net/en/damascus/vendor/{vid}",
        })
    return vendors


def _parse_catalogue(data: dict, restaurant_id: str) -> list[dict]:
    items = []
    seen_ids: set = set()
    for section in data.get("catalog", []):
        name_i18n = section.get("nameI18n") or {}
        section_name = (
            (name_i18n.get("values") or {}).get("en")
            or section.get("name")
            or "Other"
        )
        for p in section.get("products", []):
            if not p.get("visible") or not p.get("available"):
                continue
            pid = str(p.get("id", ""))
            if pid in seen_ids:
                continue
            seen_ids.add(pid)
            pname_i18n = p.get("nameI18n") or {}
            name = (
                (pname_i18n.get("values") or {}).get("en")
                or p.get("name")
                or ""
            )
            if not name:
                continue
            desc_i18n = p.get("descriptionI18n") or {}
            desc = (
                (desc_i18n.get("values") or {}).get("en")
                or p.get("description")
                or None
            )
            items.append({
                "id": f"{restaurant_id}_{pid}",
                "restaurant_id": restaurant_id,
                "name": name,
                "description": desc,
                "price": _float(p.get("price")),
                "section": section_name,
            })
    return items


def _float(val) -> Optional[float]:
    if val is None:
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


async def _scrape_vendor_menu(vendor_id: str, vendor_name: str) -> list[dict]:
    url = f"{API_BASE}/vendors/{vendor_id}/catalogue-page"
    try:
        body = await _aget(url)
        data = json.loads(body.decode("utf-8"))
        return _parse_catalogue(data, vendor_id)
    except Exception as e:
        print(f"[scraper]   ERROR menu {vendor_name}: {e}")
        return []


async def scrape_city(city: str = "damascus") -> dict:
    db.init_db()
    results = {"city": city, "restaurants_scraped": 0, "items_scraped": 0, "errors": []}

    print(f"[scraper] Fetching restaurant list for {city}...")
    try:
        body = await _aget(f"{API_BASE}/public/localities/{city}/main-page/v2")
        data = json.loads(body.decode("utf-8"))
        vendors = _parse_vendors(data)
    except Exception as e:
        results["errors"].append(f"List fetch: {e}")
        print(f"[scraper] ERROR fetching list: {e}")
        return results

    print(f"[scraper] Found {len(vendors)} restaurants, fetching menus concurrently...")

    for v in vendors:
        db.upsert_restaurant(v)
    results["restaurants_scraped"] = len(vendors)

    semaphore = asyncio.Semaphore(CONCURRENCY)

    async def fetch_one(vendor: dict):
        async with semaphore:
            items = await _scrape_vendor_menu(vendor["id"], vendor["name"])
            if items:
                db.clear_restaurant_menu(vendor["id"])
                db.upsert_menu_items(items)
                results["items_scraped"] += len(items)

    await asyncio.gather(*[fetch_one(v) for v in vendors])
    print(f"[scraper] Done: {results['restaurants_scraped']} restaurants, {results['items_scraped']} items")
    return results


if __name__ == "__main__":
    result = asyncio.run(scrape_city())
    print(json.dumps(result, indent=2))
