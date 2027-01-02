#!/usr/bin/env python3
"""Copy published schedules and standings from official league feeds.

Each source writes one file in data/feeds/. scripts/generate-games.py merges
those files into the catalog, and lib/standings.ts reads the standings rows.

Rules:
- Facts only: dates, start times, opponents, venues and records. Never prices.
- A source that fails, or returns something that looks wrong, keeps its last
  good file. The job carries on, and the old asOf date shows its age.
"""

from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
FEEDS = ROOT / "data" / "feeds"
PT = ZoneInfo("America/Los_Angeles")

MLB_API = "https://statsapi.mlb.com/api/v1"
MARINERS = 136
AL = 103
# A full season has 81 homes. Fewer than this means a partial or broken reply.
MIN_MLB_HOMES = 70


class FeedError(Exception):
    """The source answered, but not with something safe to publish."""


def fetch_json(url: str, params: dict | None = None) -> dict:
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read())


def clock_pt(utc_iso: str) -> tuple[str, str]:
    """A UTC timestamp as (Pacific date, '7:10 PM')."""
    local = datetime.fromisoformat(utc_iso.replace("Z", "+00:00")).astimezone(PT)
    return local.date().isoformat(), f"{local.hour % 12 or 12}:{local.minute:02d} {'AM' if local.hour < 12 else 'PM'}"


def ordinal(n: int) -> str:
    if 10 <= n % 100 <= 20:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th') }"


def parse_mlb_games(payload: dict, season: int) -> list[dict]:
    """Seattle's home games that are still on the schedule at T-Mobile Park."""
    games = []
    homes = 0
    seen: set[str] = set()
    for day in payload.get("dates", []):
        for raw in day.get("games", []):
            if raw["teams"]["home"]["team"]["id"] != MARINERS or raw.get("gameType") != "R":
                continue
            homes += 1
            # A postponed game is listed again on its new date.
            if raw["status"]["detailedState"].startswith(("Postponed", "Cancelled")):
                continue
            if raw["venue"]["name"] != "T-Mobile Park":
                continue
            iso = raw["officialDate"]
            slug = f"mariners-mlb-{iso.replace('-', '')}"
            number = raw.get("gameNumber", 1)
            if number > 1:
                slug += f"-g{number}"
            if slug in seen:
                continue
            seen.add(slug)
            _, clock = clock_pt(raw["gameDate"])
            games.append(
                {
                    "id": slug,
                    "date": iso,
                    "opponent": raw["teams"]["away"]["team"]["name"],
                    "venue": "T-Mobile Park",
                    "timePt": "TBD" if raw["status"].get("startTimeTBD") else clock,
                }
            )
    if homes < MIN_MLB_HOMES:
        raise FeedError(f"MLB {season}: only {homes} home games listed")
    return sorted(games, key=lambda g: g["id"])


def parse_mlb_standing(payload: dict, season: int, today: str) -> dict | None:
    """Seattle's row, or None before the season has a game."""
    for division in payload.get("records", []):
        teams = division.get("teamRecords", [])
        for row in teams:
            if row["team"]["id"] != MARINERS:
                continue
            played = row["gamesPlayed"]
            if not played:
                return None
            wins, losses = row["leagueRecord"]["wins"], row["leagueRecord"]["losses"]
            if wins + losses != played:
                raise FeedError(f"MLB {season}: {wins}-{losses} does not add up to {played} games")
            rank = int(row["divisionRank"])
            name = division["division"]["nameShort"]
            last10 = next(
                (r for r in row["records"]["splitRecords"] if r["type"] == "lastTen"), None
            )
            back = row["gamesBack"]
            final = played >= 162
            standing = {
                "id": f"mariners-mlb-{season}",
                "team": "Seattle Mariners",
                "sport": "MLB",
                "league": "MLB",
                "conference": "American League",
                "division": name,
                "season": str(season),
                "status": "published",
                "final": final,
                "wins": wins,
                "losses": losses,
                "gamesPlayed": played,
                "pct": row["leagueRecord"]["pct"],
                "rank": rank,
                "rankOf": len(teams),
                "gamesBack": 0 if back == "-" else float(back),
                "streak": row.get("streak", {}).get("streakCode"),
                "recordLabel": f"{wins}–{losses}",
                "positionLabel": f"{ordinal(rank)} in {name}",
                "source": "MLB Stats API standings",
                "sourceUrl": "https://www.mlb.com/mariners/standings",
                "asOf": today,
            }
            if last10:
                standing["last10"] = f"{last10['wins']}-{last10['losses']}"
            if standing["gamesBack"] == int(standing["gamesBack"]):
                standing["gamesBack"] = int(standing["gamesBack"])
            if final:
                standing["note"] = "Final regular-season record."
            return standing
    raise FeedError(f"MLB {season}: Seattle is missing from the standings")


def sync_mlb(now: datetime) -> dict:
    today = now.date().isoformat()
    # From November, the season to plan for is next year's, once it is published.
    seasons = [now.year + 1, now.year] if now.month >= 11 else [now.year]
    for season in seasons:
        try:
            schedule = fetch_json(
                f"{MLB_API}/schedule",
                {"sportId": 1, "teamId": MARINERS, "season": season, "gameType": "R"},
            )
            games = parse_mlb_games(schedule, season)
            break
        except FeedError:
            if season == seasons[-1]:
                raise
    standing = None
    for year in (now.year, now.year - 1):
        reply = fetch_json(
            f"{MLB_API}/standings", {"leagueId": AL, "season": year, "hydrate": "division"}
        )
        standing = parse_mlb_standing(reply, year, today) if reply.get("records") else None
        if standing:
            break
    return {
        "source": "MLB Stats API",
        "sourceUrl": "https://www.mlb.com/mariners/schedule",
        "team": "Seattle Mariners",
        "sport": "MLB",
        "season": str(season),
        "asOf": today,
        "games": games,
        "standings": [standing] if standing else [],
    }


SOURCES = {"mlb": sync_mlb}


def keep_past_seasons(feed: dict, previous: dict | None) -> dict:
    """Saved lists can point at last season's games, so those stay on file."""
    if previous and feed["games"]:
        first = feed["games"][0]["date"]
        year = first[:4]
        older = [g for g in previous.get("games", []) if g["date"] < first and g["date"][:4] != year]
        feed["games"] = older + feed["games"]
    return feed


def main() -> None:
    now = datetime.now(PT)
    FEEDS.mkdir(parents=True, exist_ok=True)
    for name, sync in SOURCES.items():
        path = FEEDS / f"{name}.json"
        try:
            previous = json.loads(path.read_text()) if path.is_file() else None
            feed = keep_past_seasons(sync(now), previous)
        except (OSError, ValueError, KeyError, TypeError, IndexError, FeedError) as error:
            kept = "kept the last good copy" if path.is_file() else "no earlier copy to keep"
            print(f"::warning::{name} sync failed, {kept}: {error!r}", file=sys.stderr)
            continue
        path.write_text(json.dumps(feed, indent=2, ensure_ascii=False) + "\n")
        print(f"{name}: {len(feed['games'])} home games for {feed['season']}, {len(feed['standings'])} standings row(s)")


if __name__ == "__main__":
    main()
