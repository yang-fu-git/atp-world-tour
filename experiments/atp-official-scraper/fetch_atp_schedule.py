from __future__ import annotations

import argparse
import json
import re
import time
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup


BASE_URL = "https://www.atptour.com"
TOURNAMENTS_URL = f"{BASE_URL}/en/tournaments"
CURRENT_EVENTS_URL = f"{BASE_URL}/en/scores/current"
GEOCODE_URL = "https://nominatim.openstreetmap.org/search"
HEADERS = {
    "User-Agent": "ATP-World-Tour-Map/1.0 (local development project)",
}
MONTHS = {
    "January": 1,
    "February": 2,
    "March": 3,
    "April": 4,
    "May": 5,
    "June": 6,
    "July": 7,
    "August": 8,
    "September": 9,
    "October": 10,
    "November": 11,
    "December": 12,
}
COUNTRIES = sorted(
    {
        "Argentina",
        "Australia",
        "Austria",
        "Belgium",
        "Brazil",
        "Canada",
        "Chile",
        "China",
        "Croatia",
        "Czech Republic",
        "Denmark",
        "Ecuador",
        "France",
        "Germany",
        "Great Britain",
        "Hong Kong",
        "Hungary",
        "India",
        "Italy",
        "Japan",
        "Kazakhstan",
        "Mexico",
        "Monaco",
        "Morocco",
        "Netherlands",
        "New Zealand",
        "Portugal",
        "Qatar",
        "Romania",
        "Saudi Arabia",
        "Serbia",
        "South Africa",
        "South Korea",
        "Spain",
        "Sweden",
        "Switzerland",
        "Taiwan",
        "Thailand",
        "Turkey",
        "United Arab Emirates",
        "United States",
    },
    key=len,
    reverse=True,
)
MANUAL_LOCATIONS = {
    "wimbledon": {
        "name": "Wimbledon",
        "city": "London",
        "country": "Great Britain",
        "locationQuery": "London, Great Britain",
        "lat": 51.4337,
        "lng": -0.2140,
    },
    "roland-garros": {
        "name": "Roland Garros",
        "city": "Paris",
        "country": "France",
        "locationQuery": "Paris, France",
        "lat": 48.8470,
        "lng": 2.2498,
    },
    "us-open": {
        "name": "US Open",
        "city": "New York",
        "country": "United States",
        "locationQuery": "New York, United States",
        "lat": 40.7498,
        "lng": -73.8476,
    },
    "nitto-atp-finals": {
        "name": "Nitto ATP Finals",
        "city": "Turin",
        "country": "Italy",
        "locationQuery": "Turin, Italy",
        "lat": 45.0703,
        "lng": 7.6869,
    },
    "davis-cup-finals": {
        "name": "Davis Cup Finals",
        "city": "Bologna",
        "country": "Italy",
        "locationQuery": "Bologna, Italy",
        "lat": 44.4949,
        "lng": 11.3426,
    },
}


def parse_args() -> argparse.Namespace:
    base_dir = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Fetch ATP schedule data for the map UI.")
    parser.add_argument(
        "--output",
        default=str(base_dir / "data" / "schedule.json"),
        help="Path to the output JSON file.",
    )
    parser.add_argument(
        "--cache",
        default=str(base_dir / "data" / "geocode-cache.json"),
        help="Path to the geocoding cache file.",
    )
    parser.add_argument(
        "--skip-geocode",
        action="store_true",
        help="Skip coordinate lookup and only write parsed schedule data.",
    )
    return parser.parse_args()


def normalize_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", value.replace("\xa0", " ")).strip()


def get_tournament_slug(url: str) -> str:
    path_parts = [part for part in urlparse(url).path.split("/") if part]
    return path_parts[2] if len(path_parts) >= 5 else path_parts[-2]


def fetch_html(url: str) -> str:
    response = requests.get(url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    return response.text


def parse_date_range(raw_date: str) -> tuple[str, str]:
    normalized = normalize_whitespace(raw_date)

    same_month_match = re.fullmatch(
        r"(?P<start_day>\d{1,2})\s*-\s*(?P<end_day>\d{1,2})\s+(?P<month>[A-Za-z]+),\s*(?P<year>\d{4})",
        normalized,
    )
    if same_month_match:
        month = MONTHS[same_month_match.group("month")]
        year = int(same_month_match.group("year"))
        start_date = date(year, month, int(same_month_match.group("start_day")))
        end_date = date(year, month, int(same_month_match.group("end_day")))
        return start_date.isoformat(), end_date.isoformat()

    cross_month_match = re.fullmatch(
        r"(?P<start_day>\d{1,2})\s+(?P<start_month>[A-Za-z]+)\s*-\s*(?P<end_day>\d{1,2})\s+(?P<end_month>[A-Za-z]+),\s*(?P<year>\d{4})",
        normalized,
    )
    if cross_month_match:
        year = int(cross_month_match.group("year"))
        start_date = date(
            year,
            MONTHS[cross_month_match.group("start_month")],
            int(cross_month_match.group("start_day")),
        )
        end_date = date(
            year,
            MONTHS[cross_month_match.group("end_month")],
            int(cross_month_match.group("end_day")),
        )
        return start_date.isoformat(), end_date.isoformat()

    raise ValueError(f"Unsupported date format: {raw_date}")


def split_location_and_name(headline: str, slug: str) -> dict[str, Any]:
    manual = MANUAL_LOCATIONS.get(slug)
    if manual:
        return manual.copy()

    if "," not in headline:
        return {
            "name": headline,
            "city": headline,
            "country": "",
            "locationQuery": headline,
        }

    city_part, remainder = [part.strip() for part in headline.split(",", 1)]
    country = next((item for item in COUNTRIES if remainder.startswith(item)), "")
    if country:
        tournament_name = remainder[len(country) :].strip(" -")
        if tournament_name:
            return {
                "name": tournament_name,
                "city": city_part,
                "country": country,
                "locationQuery": f"{city_part}, {country}",
            }

    parts = headline.rsplit(" ", 1)
    if len(parts) == 2 and parts[1] in COUNTRIES:
        return {
            "name": parts[0],
            "city": parts[0],
            "country": parts[1],
            "locationQuery": headline,
        }

    return {
        "name": headline,
        "city": city_part,
        "country": country,
        "locationQuery": headline,
    }


def parse_category(text: str) -> str:
    if "Masters 1000" in text:
        return "ATP Masters 1000"
    if "ATP Finals" in text:
        return "ATP Finals"
    if "grandslam" in text.lower():
        return "Grand Slam"
    if re.search(r"\b500\b", text):
        return "ATP 500"
    if re.search(r"\b250\b", text):
        return "ATP 250"
    return "ATP Tour"


def parse_surface(text: str) -> str:
    normalized = normalize_whitespace(text)
    for surface in [
        "Hard Outdoor",
        "Hard Indoor",
        "Clay Outdoor",
        "Clay Indoor",
        "Grass Outdoor",
        "Grass Indoor",
    ]:
        if surface in normalized:
            return surface
    return ""


def parse_current_event_urls(html: str) -> set[str]:
    soup = BeautifulSoup(html, "html.parser")
    current_urls: set[str] = set()

    for anchor in soup.select('a[href*="/en/tournaments/"][href$="/overview"]'):
        href = anchor.get("href")
        if not href:
            continue
        current_urls.add(urljoin(BASE_URL, href.split("?")[0]))

    return current_urls


def parse_schedule(html: str, current_urls: set[str]) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "html.parser")
    today = date.today()
    tournaments: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for anchor in soup.select('a[href*="/en/tournaments/"][href$="/overview"]'):
        href = anchor.get("href")
        if not href:
            continue

        overview_url = urljoin(BASE_URL, href.split("?")[0])
        if overview_url in seen_urls:
            continue

        text = normalize_whitespace(anchor.get_text(" ", strip=True))
        if "|" not in text:
            continue

        headline, raw_date = [part.strip() for part in text.split("|", 1)]
        slug = get_tournament_slug(overview_url)

        try:
            start_date, end_date = parse_date_range(raw_date)
        except ValueError:
            continue

        identity = split_location_and_name(headline, slug)
        surrounding_text = normalize_whitespace(anchor.parent.get_text(" ", strip=True))
        category = parse_category(surrounding_text)
        surface = parse_surface(surrounding_text)

        start_obj = date.fromisoformat(start_date)
        end_obj = date.fromisoformat(end_date)
        if overview_url in current_urls or start_obj <= today <= end_obj:
            status = "current"
        elif today > end_obj:
            status = "completed"
        else:
            status = "upcoming"

        tournament = {
            "id": f"{slug}-{start_obj.year}",
            "slug": slug,
            "name": identity["name"],
            "city": identity["city"],
            "country": identity["country"],
            "locationQuery": identity["locationQuery"],
            "startDate": start_date,
            "endDate": end_date,
            "status": status,
            "category": category,
            "surface": surface,
            "overviewUrl": overview_url,
        }

        if "lat" in identity and "lng" in identity:
            tournament["lat"] = identity["lat"]
            tournament["lng"] = identity["lng"]

        tournaments.append(tournament)
        seen_urls.add(overview_url)

    return tournaments


def load_cache(cache_path: Path) -> dict[str, dict[str, float]]:
    if not cache_path.exists():
        return {}

    with cache_path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def save_cache(cache_path: Path, cache: dict[str, dict[str, float]]) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    with cache_path.open("w", encoding="utf-8") as handle:
        json.dump(cache, handle, ensure_ascii=False, indent=2)


def geocode_query(session: requests.Session, query: str) -> dict[str, float] | None:
    response = session.get(
        GEOCODE_URL,
        params={
            "q": query,
            "format": "jsonv2",
            "limit": 1,
        },
        headers=HEADERS,
        timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    if not payload:
        return None

    first = payload[0]
    return {
        "lat": float(first["lat"]),
        "lng": float(first["lon"]),
    }


def geocode_tournaments(tournaments: list[dict[str, Any]], cache_path: Path) -> None:
    cache = load_cache(cache_path)

    with requests.Session() as session:
        for tournament in tournaments:
            if "lat" in tournament and "lng" in tournament:
                continue

            candidates = [
                tournament.get("locationQuery", ""),
                ", ".join(part for part in [tournament.get("city", ""), tournament.get("country", "")] if part),
                tournament.get("name", ""),
            ]
            unique_candidates = [candidate for candidate in dict.fromkeys(candidates) if candidate]

            for query in unique_candidates:
                if query in cache:
                    tournament.update(cache[query])
                    break

                result = geocode_query(session, query)
                time.sleep(1)
                if result:
                    cache[query] = result
                    tournament.update(result)
                    break

    save_cache(cache_path, cache)


def write_output(output_path: Path, tournaments: list[dict[str, Any]]) -> None:
    payload = {
        "meta": {
            "source": "ATP Tour",
            "generatedAt": datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "total": len(tournaments),
        },
        "tournaments": tournaments,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)


def main() -> None:
    args = parse_args()
    output_path = Path(args.output)
    cache_path = Path(args.cache)

    tournaments_html = fetch_html(TOURNAMENTS_URL)
    current_html = fetch_html(CURRENT_EVENTS_URL)

    current_urls = parse_current_event_urls(current_html)
    tournaments = parse_schedule(tournaments_html, current_urls)

    if not tournaments:
        raise RuntimeError(
            "ATP page returned no tournament entries. "
            "The site is likely serving a Cloudflare-protected shell instead of the rendered calendar, "
            "so the existing data file was left untouched."
        )

    if not args.skip_geocode:
        geocode_tournaments(tournaments, cache_path)

    write_output(output_path, tournaments)
    print(f"Wrote {len(tournaments)} tournaments to {output_path}")


if __name__ == "__main__":
    main()