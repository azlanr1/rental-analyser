"""
OpenRent London rental listings scraper (student coursework project).

Responsible-scraping rules built in:
  - checks robots.txt before every page and skips anything it disallows
  - identifies itself honestly with a descriptive User-Agent
  - small and slow: a few pages per area, with a pause between requests
  - stores no personal data (no landlord names, phone numbers or descriptions)
  - if the site refuses a request, it stops for that area instead of retrying

Each run saves:
  data/scraped/listings_YYYY-MM-DD.csv   (today's snapshot)
  data/scraped/all_listings.csv          (every run combined, used for trends)
"""

import os
import re
import sys
import time
import urllib.robotparser
from datetime import date

import pandas as pd
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://www.openrent.co.uk"
USER_AGENT = "RentalAnalyserStudentProject/1.0 (university coursework)"
AREAS = ["London", "Croydon", "Harrow", "Stratford", "Wimbledon", "Bromley"]
PAGES_PER_AREA = 2        # 20 listings per page
DELAY_SECONDS = 5         # pause between requests

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(PROJECT_DIR, "data", "scraped")

POSTCODE_DISTRICT = re.compile(r"^([A-Z]{1,2})\d[A-Z\d]?$")


def property_group(title_start):
    """Map OpenRent's description (e.g. '2 Bed Flat') to the model's 4 groups."""
    t = title_start.lower()
    if "room" in t or "share" in t:
        return "Shared"
    if "studio" in t:
        return "Studio"
    if any(w in t for w in ["house", "terrace", "bungalow", "cottage", "detached", "mews"]):
        return "House"
    if any(w in t for w in ["flat", "apartment", "maisonette", "penthouse"]):
        return "Flat"
    return "Other"


def parse_listings(html, scraped_date, search_area):
    """Pull the useful fields out of one search-results page."""
    soup = BeautifulSoup(html, "html.parser")
    rows = []

    for card in soup.select("a.search-property-card"):
        listing_id = card.get("href", "").rstrip("/").split("/")[-1]

        # Monthly price: first '£' amount inside the 'per month' block
        price_block = card.select_one(".pim")
        price_match = re.search(r"£([\d,]+)", price_block.get_text(" ")) if price_block else None
        if not price_match:
            continue
        rent = int(price_match.group(1).replace(",", ""))

        # Title, e.g. '2 Bed Flat, Drury Lane, WC2B' (normal and featured cards)
        title_el = (card.select_one("div.fw-medium.text-primary.fs-3")
                    or card.select_one("div.fw-medium.fs-4.line-clamp-2"))
        if not title_el:
            continue
        title = title_el.get_text(" ", strip=True)
        parts = [p.strip() for p in title.split(",")]
        district = parts[-1].upper()
        area_match = POSTCODE_DISTRICT.match(district)

        # Bullet list, e.g. ['2 Beds', '1 Bath', 'Furnished']
        items = [li.get_text(strip=True) for li in card.select("ul.list-unstyled li")]
        beds = next((int(m.group(1)) for i in items if (m := re.match(r"(\d+) Beds?", i))), None)
        baths = next((int(m.group(1)) for i in items if (m := re.match(r"(\d+) Baths?", i))), None)
        furnishing = next((i for i in items if "furnished" in i.lower()), "Unknown")

        group = property_group(parts[0])
        if group == "Studio":
            beds = 0
        elif group == "Shared" and beds is None:
            beds = 1   # one room available

        rows.append({
            "scraped_date": scraped_date,
            "search_area": search_area,
            "listing_id": listing_id,
            "rent": rent,
            "property_group": group,
            "bedrooms": beds,
            "bathrooms": baths,
            "furnish_type": furnishing,
            "subdistrict_code": district if area_match else "Unknown",
            "postcode_area": area_match.group(1) if area_match else "Unknown",
        })
    return rows


def scrape():
    today = date.today().isoformat()
    robots = urllib.robotparser.RobotFileParser(f"{BASE_URL}/robots.txt")
    robots.read()
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT

    all_rows = []
    for area in AREAS:
        for page in range(PAGES_PER_AREA):
            url = f"{BASE_URL}/properties-to-rent/{area.lower()}?term={area}&skip={page * 20}"
            if not robots.can_fetch(USER_AGENT, url):
                print(f"Skipped (robots.txt): {url}")
                break
            response = session.get(url, timeout=20)
            if response.status_code != 200:
                print(f"Stopped {area}: status {response.status_code}")
                break
            rows = parse_listings(response.text, today, area)
            print(f"{area} page {page + 1}: {len(rows)} listings")
            all_rows.extend(rows)
            time.sleep(DELAY_SECONDS)

    if not all_rows:
        print("No listings collected.")
        return

    df = pd.DataFrame(all_rows).drop_duplicates(subset=["scraped_date", "listing_id"])
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    df.to_csv(os.path.join(OUTPUT_DIR, f"listings_{today}.csv"), index=False)

    # Add today's snapshot to the combined history (replacing any earlier run today)
    history_path = os.path.join(OUTPUT_DIR, "all_listings.csv")
    if os.path.exists(history_path):
        history = pd.read_csv(history_path, dtype={"listing_id": str})
        history = history[history["scraped_date"] != today]
        df = pd.concat([history, df], ignore_index=True)
    df.to_csv(history_path, index=False)
    print(f"Saved {len(all_rows)} rows for {today}. History now has {len(df)} rows.")


if __name__ == "__main__":
    # 'python scraper.py test' parses the saved sample page without going online
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        with open(os.path.join(OUTPUT_DIR, "sample_page.html"), encoding="utf-8") as f:
            print(pd.DataFrame(parse_listings(f.read(), date.today().isoformat(), "London")))
    else:
        scrape()