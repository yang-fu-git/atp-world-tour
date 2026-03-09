from __future__ import annotations

import argparse
import json
import re
import time
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup


ATP_SCHEDULE_URL = "https://www.espn.com/tennis/schedule"
WTA_SCHEDULE_URL = "https://www.espn.com/tennis/schedule/_/type/wta"
GEOCODE_URL = "https://nominatim.openstreetmap.org/search"
BASE_DIR = Path(__file__).resolve().parents[1]
VENUE_OVERRIDES_PATH = BASE_DIR / "data" / "venue-overrides.json"
HEADERS = {
    "User-Agent": "ATP-World-Tour-Map/1.0 (local development project)",
}
MONTHS = {
    "Jan": 1,
    "Feb": 2,
    "Mar": 3,
    "Apr": 4,
    "May": 5,
    "Jun": 6,
    "Jul": 7,
    "Aug": 8,
    "Sep": 9,
    "Oct": 10,
    "Nov": 11,
    "Dec": 12,
}
STATUS_BY_TABLE_INDEX = {
    0: "current",
    1: "upcoming",
    2: "completed",
}
COUNTRY_ALIASES = {
    "USA": "United States",
    "China PR": "China",
}
CATEGORY_RULES = [
    ("BNP Paribas Open", "ATP Masters 1000"),
    ("Miami Open", "ATP Masters 1000"),
    ("Rolex Monte-Carlo Masters", "ATP Masters 1000"),
    ("Mutua Madrid Open", "ATP Masters 1000"),
    ("Internazionali BNL d'Italia", "ATP Masters 1000"),
    ("National Bank Open", "ATP Masters 1000"),
    ("Cincinnati Open", "ATP Masters 1000"),
    ("Rolex Shanghai Masters", "ATP Masters 1000"),
    ("Rolex Paris Masters", "ATP Masters 1000"),
    ("Australian Open", "Grand Slam"),
    ("Roland Garros", "Grand Slam"),
    ("Wimbledon", "Grand Slam"),
    ("US Open", "Grand Slam"),
    ("Nitto ATP Finals", "ATP Finals"),
    ("Barcelona Open Banc Sabadell", "ATP 500"),
    ("BMW Open by Bitpanda", "ATP 500"),
    ("Bitpanda Hamburg Open", "ATP 500"),
    ("Terra Wortmann Open", "ATP 500"),
    ("HSBC Championships", "ATP 500"),
    ("Mubadala Citi DC Open", "ATP 500"),
    ("China Open", "ATP 500"),
    ("Japan Open Tennis Championships", "ATP 500"),
    ("Erste Bank Open", "ATP 500"),
    ("Swiss Indoors Basel", "ATP 500"),
    ("ABN AMRO Open", "ATP 500"),
    ("Dubai Duty Free Tennis Championships", "ATP 500"),
    ("Dallas Open", "ATP 500"),
    ("Mexican Open", "ATP 500"),
    ("Rio Open", "ATP 500"),
    ("Laver Cup", "Team Event"),
    ("Davis Cup", "Team Event"),
]
WTA_CATEGORY_RULES = [
    ("BNP Paribas Open", "WTA 1000"),
    ("Miami Open", "WTA 1000"),
    ("Mutua Madrid Open", "WTA 1000"),
    ("Internazionali BNL d'Italia", "WTA 1000"),
    ("Kinoshita Group Japan Open", "WTA 500"),
    ("National Bank Open", "WTA 1000"),
    ("Cincinnati Open", "WTA 1000"),
    ("China Open", "WTA 1000"),
    ("Dongfeng Voyah Wuhan Open", "WTA 1000"),
    ("Dubai Duty Free Tennis Championships", "WTA 1000"),
    ("Qatar Total Energies Open", "WTA 1000"),
    ("WTA Finals", "WTA Finals"),
    ("Australian Open", "Grand Slam"),
    ("Roland Garros", "Grand Slam"),
    ("Wimbledon", "Grand Slam"),
    ("US Open", "Grand Slam"),
    ("Porsche Tennis Grand Prix", "WTA 500"),
    ("Credit One Charleston Open", "WTA 500"),
    ("Berlin Tennis Open by HYLO", "WTA 500"),
    ("The HSBC Championships", "WTA 500"),
    ("Bad Homburg Open powered by Solarwatt", "WTA 500"),
    ("Mubadala Citi DC Open", "WTA 500"),
    ("Toray Pan Pacific Open Tennis", "WTA 500"),
    ("Brisbane International presented by ANZ", "WTA 500"),
    ("Adelaide International", "WTA 500"),
    ("Mérida Open Akron", "WTA 500"),
]
SURFACE_RULES = [
    ("ABN Amro Open", "Hard Indoor"),
    ("ASB Classic", "Hard Outdoor"),
    ("Abierto Mexicano Telcel presentado por HSBC", "Hard Outdoor"),
    ("Adelaide International", "Hard Outdoor"),
    ("Almaty Open", "Hard Indoor"),
    ("Australian Open", "Hard Outdoor"),
    ("BCI Seguros Chile Open", "Clay Outdoor"),
    ("BMW Open by Bitpanda", "Clay Outdoor"),
    ("BNP Paribas Fortis European Open", "Hard Indoor"),
    ("BNP Paribas Nordic Open", "Hard Indoor"),
    ("BNP Paribas Open", "Hard Outdoor"),
    ("Bank of China Hong Kong Tennis Open", "Hard Outdoor"),
    ("Barcelona Open Banc Sabadell", "Clay Outdoor"),
    ("Bitpanda Hamburg Open", "Clay Outdoor"),
    ("Boss Open", "Grass Outdoor"),
    ("Brisbane International presented by ANZ", "Hard Outdoor"),
    ("Chengdu Open", "Hard Outdoor"),
    ("China Open", "Hard Outdoor"),
    ("Cincinnati Open", "Hard Outdoor"),
    ("Delray Beach Open", "Hard Outdoor"),
    ("Dubai Duty Free Tennis Championships", "Hard Outdoor"),
    ("EFG Swiss Open Gstaad", "Clay Outdoor"),
    ("Erste Bank Open", "Hard Indoor"),
    ("Fayez Sarofim & Co. U.S. Men's Clay Court Championship", "Clay Outdoor"),
    ("Generali Open", "Clay Outdoor"),
    ("Gonet Geneva Open", "Clay Outdoor"),
    ("Grand Prix Auvergne-Rhone-Alpes", "Hard Indoor"),
    ("Grand Prix Auvergne-Rhône-Alpes", "Hard Indoor"),
    ("Grand Prix Hassan II", "Clay Outdoor"),
    ("HSBC Championships", "Grass Outdoor"),
    ("Hangzhou Open", "Hard Outdoor"),
    ("IEB+ Argentina Open", "Clay Outdoor"),
    ("Internazionali BNL d'Italia", "Clay Outdoor"),
        ("Internationaux de Strasbourg", "Clay Outdoor"),
    ("Kinoshita Group Japan Open Tennis Championships", "Hard Outdoor"),
    ("Lexus Eastbourne Open", "Grass Outdoor"),
    ("Libéma Open", "Grass Outdoor"),
    ("Mallorca Championships presented by Ecotrans Group", "Grass Outdoor"),
    ("Miami Open presented by Itau", "Hard Outdoor"),
    ("Mifel Tennis Open by Telcel Oppo", "Hard Outdoor"),
    ("Millennium Estoril Open", "Clay Outdoor"),
    ("Mubadala Citi DC Open", "Hard Outdoor"),
    ("Mutua Madrid Open", "Clay Outdoor"),
    ("National Bank Open presented by Rogers", "Hard Outdoor"),
    ("Nexo Dallas Open", "Hard Indoor"),
    ("Next Gen ATP Finals presented by PIF", "Hard Indoor"),
    ("Nitto ATP Finals", "Hard Indoor"),
    ("Nordea Open", "Clay Outdoor"),
    ("Open Occitanie", "Hard Indoor"),
    ("Plava Laguna Croatia Open Umag", "Clay Outdoor"),
    ("Qatar ExxonMobil Open", "Hard Outdoor"),
    ("Rio Open presented by Claro", "Clay Outdoor"),
    ("Roland Garros", "Clay Outdoor"),
    ("Rolex Monte-Carlo Masters", "Clay Outdoor"),
    ("Rolex Paris Masters", "Hard Indoor"),
    ("Rolex Shanghai Masters", "Hard Outdoor"),
    ("Swiss Indoors Basel", "Hard Indoor"),
    ("Terra Wortmann Open", "Grass Outdoor"),
    ("Tiriac Open presented by UniCredit Bank", "Clay Outdoor"),
    ("US Open", "Hard Outdoor"),
    ("Wimbledon", "Grass Outdoor"),
    ("Winston-Salem Open", "Hard Outdoor"),
    ("ATX Open", "Hard Outdoor"),
    ("Abierto GNP Seguros", "Hard Outdoor"),
    ("AUX Ningbo Open", "Hard Outdoor"),
    ("Austin 125", "Hard Outdoor"),
    ("Bad Homburg Open powered by Solarwatt", "Grass Outdoor"),
    ("Berlin Tennis Open by HYLO", "Grass Outdoor"),
    ("Catalonia Open Solgironès", "Clay Outdoor"),
    ("Chennai Open", "Hard Outdoor"),
    ("Copa Colsanitas Colsubsidio", "Clay Outdoor"),
    ("Credit One Charleston Open", "Clay Outdoor"),
    ("Dongfeng Voyah Wuhan Open", "Hard Outdoor"),
    ("Dow Tennis Classic", "Hard Indoor"),
    ("Dubai Duty Free Tennis Championships", "Hard Outdoor"),
    ("Dubrovnik Open", "Clay Outdoor"),
    ("Grand Prix Open Villa de Madrid by Silverway", "Clay Outdoor"),
    ("Grand Prix Son Altesse Royale La Princesse Lalla Meryem", "Clay Outdoor"),
    ("Guadalajara Open Akron presented by Santander", "Hard Outdoor"),
    ("Guangzhou Open", "Hard Outdoor"),
    ("Hobart International", "Hard Outdoor"),
    ("Istanbul Open", "Clay Outdoor"),
    ("Jiangxi Open", "Hard Outdoor"),
        ("Kinoshita Group Japan Open", "Hard Outdoor"),
        ("Mubadala Abu Dhabi Open presented by Abu Dhabi Sports Council", "Hard Outdoor"),
    ("Korea Open Tennis Championships Presented by Motiva", "Hard Outdoor"),
    ("L&T Mumbai Open", "Hard Outdoor"),
    ("L'Open 35 de Saint Malo", "Clay Outdoor"),
    ("Lexus Birmingham Open", "Grass Outdoor"),
    ("Lexus Nottingham Open", "Grass Outdoor"),
    ("Livesport Prague Open", "Hard Outdoor"),
    ("MSC Hamburg Ladies Open", "Clay Outdoor"),
    ("Makarska Open", "Clay Outdoor"),
    ("Megasaray Hotels Open", "Clay Outdoor"),
    ("Mérida Open Akron", "Hard Outdoor"),
    ("Open Arena Les Sables d'Olonne", "Hard Indoor"),
    ("Open Capfinances Rouen Métropole", "Clay Indoor"),
    ("Open delle Puglie Trofeo", "Clay Outdoor"),
    ("Oeiras", "Clay Outdoor"),
    ("Ostrava Open", "Hard Indoor"),
    ("Parma Ladies Open presented by Iren", "Clay Outdoor"),
    ("Philippine Women's Open", "Hard Outdoor"),
    ("Porsche Tennis Grand Prix", "Clay Indoor"),
    ("Prudential Hong Kong Tennis Open", "Hard Outdoor"),
    ("Puerto Vallarta Open", "Hard Outdoor"),
    ("Qatar Total Energies Open", "Hard Outdoor"),
    ("SP Open", "Hard Outdoor"),
    ("Singapore Tennis Open", "Hard Indoor"),
    ("Tennis in the Land powered by Rocket", "Hard Outdoor"),
    ("Toray Pan Pacific Open Tennis", "Hard Outdoor"),
    ("Transylvania Open powered by Kaufland", "Hard Indoor"),
    ("Trophée Clarins", "Clay Outdoor"),
    ("Upper Austria Ladies Linz", "Hard Indoor"),
    ("Unicredit Iasi Open", "Clay Outdoor"),
    ("WTA Finals", "Hard Indoor"),
    ("Workday Canberra International", "Hard Outdoor"),
]
MANUAL_LOCATIONS = {
    "Wimbledon": {
        "city": "London",
        "country": "Great Britain",
        "locationQuery": "London, Great Britain",
        "lat": 51.4337,
        "lng": -0.2140,
    },
    "Roland Garros": {
        "city": "Paris",
        "country": "France",
        "locationQuery": "Paris, France",
        "lat": 48.8470,
        "lng": 2.2498,
    },
    "US Open": {
        "city": "New York",
        "country": "United States",
        "locationQuery": "New York, United States",
        "lat": 40.7498,
        "lng": -73.8476,
    },
    "Nitto ATP Finals": {
        "city": "Turin",
        "country": "Italy",
        "locationQuery": "Turin, Italy",
        "lat": 45.0703,
        "lng": 7.6869,
    },
    "Davis Cup Finals": {
        "city": "Bologna",
        "country": "Italy",
        "locationQuery": "Bologna, Italy",
        "lat": 44.4949,
        "lng": 11.3426,
    },
    "Lexus Eastbourne Open": {
        "city": "Eastbourne",
        "country": "Great Britain",
        "locationQuery": "Eastbourne, Great Britain",
        "lat": 50.7680,
        "lng": 0.2905,
    },
    "Lexus Birmingham Open": {
        "city": "Birmingham",
        "country": "Great Britain",
        "locationQuery": "Edgbaston Priory Club, Birmingham, Great Britain",
        "lat": 52.45541,
        "lng": -1.93078,
    },
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch ATP and WTA schedule data for the map UI.")
    parser.add_argument(
        "--output",
        default=str(BASE_DIR / "data" / "schedule.json"),
        help="Path to the output JSON file.",
    )
    parser.add_argument(
        "--cache",
        default=str(BASE_DIR / "data" / "geocode-cache.json"),
        help="Path to the geocoding cache file.",
    )
    parser.add_argument(
        "--skip-geocode",
        action="store_true",
        help="Skip coordinate lookup and only write parsed schedule data.",
    )
    parser.add_argument(
        "--year",
        type=int,
        default=date.today().year,
        help="Season year to parse from ESPN schedule page.",
    )
    return parser.parse_args()


def normalize_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", value.replace("\xa0", " ")).strip()


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def fetch_html(url: str) -> str:
    response = requests.get(url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    return response.text


def parse_date_range(raw_date: str, year: int) -> tuple[str, str]:
    normalized = normalize_whitespace(raw_date)
    match = re.fullmatch(
        r"(?P<start_month>[A-Z][a-z]{2})\s+(?P<start_day>\d{1,2})\s*-\s*(?:(?P<end_month>[A-Z][a-z]{2})\s+)?(?P<end_day>\d{1,2})",
        normalized,
    )
    if not match:
        raise ValueError(f"Unsupported date format: {raw_date}")

    start_month = MONTHS[match.group("start_month")]
    end_month = MONTHS[match.group("end_month") or match.group("start_month")]
    start_day = int(match.group("start_day"))
    end_day = int(match.group("end_day"))

    start_year = year
    end_year = year
    if end_month < start_month:
        end_year += 1

    start_date = date(start_year, start_month, start_day)
    end_date = date(end_year, end_month, end_day)
    return start_date.isoformat(), end_date.isoformat()


def parse_location(name: str, location_text: str) -> dict[str, Any]:
    manual = MANUAL_LOCATIONS.get(name)
    if manual:
        return manual.copy()

    parts = [normalize_whitespace(part) for part in location_text.split(",") if normalize_whitespace(part)]
    if not parts:
        return {
            "city": "",
            "country": "",
            "locationQuery": name,
        }

    city = parts[0]
    country = ", ".join(COUNTRY_ALIASES.get(part, part) for part in parts[1:]) if len(parts) > 1 else ""
    location_query = f"{city}, {country}" if country else city
    return {
        "city": city,
        "country": country,
        "locationQuery": location_query,
    }


def infer_category(name: str, tour: str) -> str:
    rules = CATEGORY_RULES if tour == "ATP" else WTA_CATEGORY_RULES

    for fragment, category in rules:
        if fragment in name:
            return category

    if name in {"Australian Open", "Roland Garros", "Wimbledon", "US Open"}:
        return "Grand Slam"

    return "ATP 250" if tour == "ATP" else "WTA Tour"


def infer_surface(name: str) -> str:
    for fragment, surface in SURFACE_RULES:
        if fragment in name:
            return surface
    return "Surface TBD"


def parse_event_id(url: str, name: str, year: int, tour: str) -> str:
    match = re.search(r"/eventId/(\d+-\d{4})", url)
    if match:
        return f"{tour.lower()}-{match.group(1)}"
    return f"{tour.lower()}-{slugify(name)}-{year}"


def parse_schedule(html: str, year: int, tour: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "html.parser")
    section = soup.find("section", class_="Card")
    if section is None:
        raise RuntimeError("Unable to find ESPN schedule section.")

    tables = section.find_all("table")
    if len(tables) < 3:
        raise RuntimeError("Unexpected ESPN schedule layout: missing schedule tables.")

    tournaments: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for table_index, table in enumerate(tables):
        status = STATUS_BY_TABLE_INDEX.get(table_index)
        if status is None:
            continue

        rows = table.find_all("tr")
        for row in rows[1:]:
            cells = row.find_all("td")
            if len(cells) < 2:
                continue

            date_text = normalize_whitespace(cells[0].get_text(" ", strip=True))
            event_cell = cells[1]
            name_element = event_cell.select_one("p.eventAndLocation__tournamentLink")
            location_element = event_cell.select_one("div.eventAndLocation__tournamentLocation")
            anchor = event_cell.find("a", href=True)

            name = normalize_whitespace(name_element.get_text(" ", strip=True) if name_element else event_cell.get_text(" ", strip=True))
            location_text = normalize_whitespace(location_element.get_text(" ", strip=True) if location_element else "")
            overview_url = anchor["href"] if anchor else ""

            start_date, end_date = parse_date_range(date_text, year)
            identity = parse_location(name, location_text)
            event_id = parse_event_id(overview_url, name, year, tour)
            if event_id in seen_ids:
                continue

            tournament = {
                "id": event_id,
                "tour": tour,
                "name": name,
                "city": identity["city"],
                "country": identity["country"],
                "locationQuery": identity["locationQuery"],
                "startDate": start_date,
                "endDate": end_date,
                "status": status,
                "category": infer_category(name, tour),
                "surface": infer_surface(name),
                "overviewUrl": overview_url,
            }

            if name in MANUAL_LOCATIONS:
                tournament["lat"] = MANUAL_LOCATIONS[name]["lat"]
                tournament["lng"] = MANUAL_LOCATIONS[name]["lng"]

            tournaments.append(tournament)
            seen_ids.add(event_id)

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


def load_venue_overrides(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}

    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)

    return payload if isinstance(payload, dict) else {}


def apply_venue_overrides(tournaments: list[dict[str, Any]], overrides: dict[str, dict[str, Any]]) -> None:
    for tournament in tournaments:
        override = overrides.get(tournament["name"])
        if not override:
            continue

        for key, value in override.items():
            tournament[key] = value


def geocode_tournaments(tournaments: list[dict[str, Any]], cache_path: Path) -> None:
    cache = load_cache(cache_path)

    with requests.Session() as session:
        for tournament in tournaments:
            if "lat" in tournament and "lng" in tournament:
                continue

            candidates = [
                tournament.get("venueAddress", ""),
                tournament.get("locationQuery", ""),
                ", ".join(part for part in [tournament.get("city", ""), tournament.get("country", "")] if part),
                tournament.get("venueName", ""),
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
    counts_by_tour = {
        "ATP": sum(1 for tournament in tournaments if tournament.get("tour") == "ATP"),
        "WTA": sum(1 for tournament in tournaments if tournament.get("tour") == "WTA"),
    }
    payload = {
        "meta": {
            "source": "ESPN Tennis Schedule",
            "generatedAt": datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "total": len(tournaments),
            "tours": counts_by_tour,
            "scheduleUrls": {
                "ATP": ATP_SCHEDULE_URL,
                "WTA": WTA_SCHEDULE_URL,
            },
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

    tournaments: list[dict[str, Any]] = []
    for tour, url in (("ATP", ATP_SCHEDULE_URL), ("WTA", WTA_SCHEDULE_URL)):
        html = fetch_html(url)
        tournaments.extend(parse_schedule(html, args.year, tour))

    if not tournaments:
        raise RuntimeError("ESPN page returned no tournament entries.")

    apply_venue_overrides(tournaments, load_venue_overrides(VENUE_OVERRIDES_PATH))

    if not args.skip_geocode:
        geocode_tournaments(tournaments, cache_path)

    write_output(output_path, tournaments)
    print(f"Wrote {len(tournaments)} tournaments to {output_path}")


if __name__ == "__main__":
    main()