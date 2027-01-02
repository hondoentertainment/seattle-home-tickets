#!/usr/bin/env python3
"""Copy published schedules and standings from league feeds (MLB, NHL, ESPN).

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
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
FEEDS = ROOT / "data" / "feeds"
PT = ZoneInfo("America/Los_Angeles")
ET = ZoneInfo("America/New_York")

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
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "schedule-sync/1.0"})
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


NHL_API = "https://api-web.nhle.com/v1"
ESPN = "https://site.api.espn.com/apis"
# The NHL plays 84 games from 2026-27.
NHL_GAMES = 84
# Only games at these buildings count as Seattle homes. The feeds list bowl
# games and overseas games with a "home" side too.
SEATTLE_VENUES = {
    "T-Mobile Park",
    "Lumen Field",
    "Climate Pledge Arena",
    "Husky Stadium",
    "Alaska Airlines Arena",
    "Redhawk Center",
}


@dataclass(frozen=True)
class Club:
    """One Seattle team in ESPN's public schedule and standings JSON."""

    path: str
    espn_id: int
    team: str
    sport: str
    league: str
    slug: str
    conference: str
    source_url: str
    # Games in a full regular season, or 0 for colleges, whose count varies.
    full_season: int = 0
    # Soccer lists upcoming games separately, and MLS leaves out the venue.
    fixtures: bool = False
    default_venue: str | None = None
    # Colleges are named by school ("Illinois"), pros in full.
    by_school: bool = False


CLUBS = {
    "seahawks": Club("football/nfl", 26, "Seattle Seahawks", "NFL", "NFL", "seahawks-nfl", "NFC",
                     "https://www.espn.com/nfl/team/_/name/sea", 17),
    "storm": Club("basketball/wnba", 14, "Seattle Storm", "WNBA", "WNBA", "storm-wnba", "Western Conference",
                  "https://www.espn.com/wnba/team/_/name/sea", 44),
    "sounders": Club("soccer/usa.1", 9726, "Seattle Sounders FC", "MLS", "MLS", "sounders-mls", "Western Conference",
                     "https://www.espn.com/soccer/standings/_/league/usa.1", 34, True, "Lumen Field"),
    "reign": Club("soccer/usa.nwsl", 15363, "Seattle Reign FC", "NWSL", "NWSL", "reign-nwsl", "NWSL",
                  "https://www.espn.com/soccer/standings/_/league/usa.nwsl", 30, True),
    "uw-football": Club("football/college-football", 264, "Washington Huskies", "NCAA Football", "NCAA",
                        "uw-fb", "Big Ten",
                        "https://www.espn.com/college-football/team/_/id/264", by_school=True),
    "uw-mbb": Club("basketball/mens-college-basketball", 264, "Washington Huskies", "NCAA Men's Basketball", "NCAA",
                   "uw-mbb", "Big Ten",
                   "https://www.espn.com/mens-college-basketball/team/_/id/264", by_school=True),
    "uw-wbb": Club("basketball/womens-college-basketball", 264, "Washington Huskies", "NCAA Women's Basketball",
                   "NCAA", "uw-wbb", "Big Ten",
                   "https://www.espn.com/womens-college-basketball/team/_/id/264", by_school=True),
    "su-mbb": Club("basketball/mens-college-basketball", 2547, "Seattle U Redhawks", "NCAA Men's Basketball", "NCAA",
                   "su-mbb", "WCC",
                   "https://www.espn.com/mens-college-basketball/team/_/id/2547", by_school=True),
    "su-wbb": Club("basketball/womens-college-basketball", 2547, "Seattle U Redhawks", "NCAA Women's Basketball",
                   "NCAA", "su-wbb", "WCC",
                   "https://www.espn.com/womens-college-basketball/team/_/id/2547", by_school=True),
}


def parse_nhl_games(payload: dict) -> list[dict]:
    """Kraken homes at Climate Pledge Arena: regular season and playoffs."""
    games = []
    for raw in payload.get("games", []):
        if raw["homeTeam"]["abbrev"] != "SEA" or raw["gameType"] not in (2, 3):
            continue
        if raw["venue"]["default"] != "Climate Pledge Arena" or raw.get("gameScheduleState") in ("PPD", "CNCL"):
            continue
        away = raw["awayTeam"]
        _, clock = clock_pt(raw["startTimeUTC"])
        tv = [b["network"] for b in raw.get("tvBroadcasts", []) if b["market"] in ("N", "H") and b["countryCode"] == "US"]
        games.append(
            {
                "id": f"kraken-nhl-{raw['gameDate'].replace('-', '')}",
                "date": raw["gameDate"],
                "opponent": f"{away['placeName']['default']} {away['commonName']['default']}",
                "venue": "Climate Pledge Arena",
                "timePt": "TBD" if raw.get("gameScheduleState") == "TBD" else clock,
                "tv": " / ".join(dict.fromkeys(tv)) or "TBD",
            }
        )
    if len(games) < 30:
        raise FeedError(f"NHL: only {len(games)} Seattle home games listed")
    return sorted(games, key=lambda g: g["id"])


def parse_nhl_standing(payload: dict, today: str) -> dict | None:
    row = next((r for r in payload.get("standings", []) if r["teamAbbrev"]["default"] == "SEA"), None)
    if row is None:
        raise FeedError("NHL: Seattle is missing from the standings")
    played, wins, losses, overtime = row["gamesPlayed"], row["wins"], row["losses"], row["otLosses"]
    if not played:
        return None
    if wins + losses + overtime != played or row["points"] != 2 * wins + overtime:
        raise FeedError("NHL: the record and points do not add up")
    season = str(row["seasonId"])
    label = f"{season[:4]}-{season[6:]}"
    division = row["divisionName"]
    in_division = sum(1 for r in payload["standings"] if r["divisionName"] == division)
    return {
        "id": f"kraken-nhl-{label}",
        "team": "Seattle Kraken",
        "sport": "NHL",
        "league": "NHL",
        "conference": f"{row['conferenceName']} Conference",
        "division": division,
        "season": label,
        "status": "published",
        "final": played >= NHL_GAMES,
        "wins": wins,
        "losses": losses,
        "otLosses": overtime,
        "gamesPlayed": played,
        "points": row["points"],
        "rank": row["divisionSequence"],
        "rankOf": in_division,
        "streak": f"{row['streakCode']}{row['streakCount']}",
        "last10": f"{row['l10Wins']}-{row['l10Losses']}-{row['l10OtLosses']}",
        "recordLabel": f"{wins}–{losses}–{overtime}",
        "positionLabel": f"{ordinal(row['divisionSequence'])} in {division} · {row['points']} pts",
        "source": "NHL standings",
        "sourceUrl": "https://www.nhl.com/standings",
        "asOf": today,
    }


def sync_nhl(now: datetime) -> dict:
    today = now.date().isoformat()
    # The next season's schedule comes out in July.
    starts = [now.year, now.year - 1] if now.month >= 7 else [now.year - 1]
    for start in starts:
        try:
            games = parse_nhl_games(fetch_json(f"{NHL_API}/club-schedule-season/SEA/{start}{start + 1}"))
            break
        except (FeedError, OSError):
            if start == starts[-1]:
                raise
    standing = parse_nhl_standing(fetch_json(f"{NHL_API}/standings/now"), today)
    return {
        "source": "NHL schedule",
        "sourceUrl": "https://www.nhl.com/kraken/schedule",
        "team": "Seattle Kraken",
        "sport": "NHL",
        "season": f"{start}-{str(start + 1)[2:]}",
        "asOf": today,
        "games": games,
        "standings": [standing] if standing else [],
    }


def parse_espn_games(payload: dict, club: Club) -> list[dict]:
    """Home games at a Seattle building, by the Pacific date."""
    games = {}
    for event in payload.get("events", []):
        contest = event["competitions"][0]
        sides = {side["homeAway"]: side["team"] for side in contest["competitors"]}
        if int(sides["home"]["id"]) != club.espn_id:
            continue
        if contest["status"]["type"]["name"] in ("STATUS_POSTPONED", "STATUS_CANCELED"):
            continue
        venue = contest.get("venue", {}).get("fullName") or club.default_venue
        if venue not in SEATTLE_VENUES:
            continue
        day, clock = clock_pt(event["date"])
        timed = event.get("timeValid", True)
        if not timed:
            # An unset time is stored as midnight Eastern, which is the day before here.
            day = datetime.fromisoformat(event["date"].replace("Z", "+00:00")).astimezone(ET).date().isoformat()
        away = sides["away"]
        tv = [b["media"]["shortName"] for b in contest.get("broadcasts", []) if b.get("media", {}).get("shortName")]
        slug = f"{club.slug}-{day.replace('-', '')}"
        games[slug] = {
            "id": slug,
            "date": day,
            "opponent": away["location"] if club.by_school else away["displayName"],
            "venue": venue,
            "timePt": clock if timed else "TBD",
            "tv": " / ".join(dict.fromkeys(tv)) or "TBD",
        }
    return sorted(games.values(), key=lambda g: g["id"])


def standing_tables(node: dict):
    table = node.get("standings") or {}
    if table.get("entries"):
        yield node.get("name", ""), table
    for child in node.get("children", []):
        yield from standing_tables(child)


def parse_espn_standing(payload: dict, club: Club, today: str) -> dict | None:
    """Seattle's row, or None before the season has a game."""
    for name, table in standing_tables(payload):
        entry = next((e for e in table["entries"] if int(e["team"]["id"]) == club.espn_id), None)
        if entry is None:
            continue
        stats = {s["name"]: s.get("displayValue") for s in reversed(entry["stats"])}
        soccer = club.path.startswith("soccer/")
        parts = [int(n) for n in stats["overall"].split("-")]
        # Soccer lists wins-draws-losses. The others list wins-losses, then ties if any.
        wins = parts[0]
        losses = parts[2] if soccer else parts[1]
        level = (parts[1] if soccer else parts[2]) if len(parts) == 3 else 0
        played = wins + losses + level
        if not played:
            return None
        if int(stats.get("wins") or wins) != wins:
            raise FeedError(f"{club.slug}: {stats['overall']} does not match {stats['wins']} wins")
        # The college football title game is in mid January; basketball ends in early April.
        start = "01-25" if club.sport == "NCAA Football" else "04-15"
        over = start <= today[5:] < "08-15"
        season = table.get("seasonDisplayName", "").split(" ")[0] or str(table["season"])
        row = {
            "id": f"{club.slug}-{season}",
            "team": club.team,
            "sport": club.sport,
            "league": club.league,
            "conference": club.conference,
            "season": season,
            "status": "published",
            "final": played >= club.full_season if club.full_season else over,
            "wins": wins,
            "losses": losses,
            "gamesPlayed": played,
            "recordLabel": "–".join(str(n) for n in parts),
            "source": "ESPN standings",
            "sourceUrl": club.source_url,
            "asOf": today,
        }
        if soccer:
            points = int(stats["points"])
            if points != 3 * wins + level:
                raise FeedError(f"{club.slug}: {points} points do not match {stats['overall']}")
            rank = int(stats["rank"])
            where = "West" if club.sport == "MLS" else club.league
            row |= {"draws": level, "points": points, "rank": rank, "rankOf": len(table["entries"]),
                    "positionLabel": f"{ordinal(rank)} in {where} · {points} pts"}
        elif club.by_school:
            conference = stats.get("vs. Conf.")
            if conference:
                row["positionLabel"] = f"{conference.replace('-', '–')} in the {club.conference}"
                row["conferenceWins"], row["conferenceLosses"] = (int(n) for n in conference.split("-")[:2])
        else:
            rank = int(stats["lockedDivRank"] if club.sport == "NFL" else stats["playoffSeed"])
            if not 1 <= rank <= len(table["entries"]):
                raise FeedError(f"{club.slug}: rank {rank} of {len(table['entries'])}")
            where = name if club.sport == "NFL" else "the West"
            row |= {"pct": stats["winPercent"], "rank": rank, "rankOf": len(table["entries"]),
                    "positionLabel": f"{ordinal(rank)} in {where}"}
            if club.sport == "NFL":
                row |= {"division": name, "ties": level}
            if stats.get("Last Ten Games"):
                row["last10"] = stats["Last Ten Games"]
        if not soccer and stats.get("streak"):
            row["streak"] = stats["streak"]
        if row["final"]:
            row["note"] = "Final record." if club.by_school else "Final regular-season record."
        return row
    raise FeedError(f"{club.slug}: Seattle is missing from the standings")


def sync_espn(club: Club, now: datetime) -> dict:
    today = now.date().isoformat()
    schedule = fetch_json(
        f"{ESPN}/site/v2/sports/{club.path}/teams/{club.espn_id}/schedule",
        {"fixture": "true"} if club.fixtures else {"seasontype": 2},
    )
    games = parse_espn_games(schedule, club)
    # After the regular season the default reply holds the playoffs, which can be at home.
    if not club.fixtures:
        later = parse_espn_games(
            fetch_json(f"{ESPN}/site/v2/sports/{club.path}/teams/{club.espn_id}/schedule"), club
        )
        games = sorted({g["id"]: g for g in [*games, *later]}.values(), key=lambda g: g["id"])
    table = f"{ESPN}/v2/sports/{club.path}/standings"
    reply = fetch_json(table, {"level": 3})
    standing = parse_espn_standing(reply, club, today)
    if standing is None:
        # A new season with no games yet: show how the last one ended.
        year = max(t["season"] for _, t in standing_tables(reply)) - 1
        standing = parse_espn_standing(fetch_json(table, {"level": 3, "season": year}), club, today)
    return {
        "source": "ESPN schedule",
        "sourceUrl": club.source_url,
        "team": club.team,
        "sport": club.sport,
        "season": schedule.get("season", {}).get("displayName", str(now.year)).split(" ")[0],
        "asOf": today,
        "games": games,
        "standings": [standing] if standing else [],
    }


SOURCES = {
    "mlb": sync_mlb,
    "nhl": sync_nhl,
    **{name: partial(sync_espn, club) for name, club in CLUBS.items()},
}


def keep_past_games(feed: dict, previous: dict | None, today: str) -> dict:
    """Saved lists can point at games already played, so those stay on file."""
    if not previous:
        return feed
    before = previous.get("games", [])
    ahead = sum(1 for g in before if g["date"] > today)
    now_ahead = sum(1 for g in feed["games"] if g["date"] > today)
    if ahead >= 4 and now_ahead < ahead / 2:
        raise FeedError(f"{ahead} upcoming games dropped to {now_ahead}")
    listed = {g["id"] for g in feed["games"]}
    # A played game inside the new list's dates that is missing from it was postponed.
    first = min((g["date"] for g in feed["games"]), default=today)
    past = [g for g in before if g["date"] < min(first, today) and g["id"] not in listed]
    feed["games"] = sorted([*past, *feed["games"]], key=lambda g: g["id"])
    return feed


def main() -> None:
    now = datetime.now(PT)
    FEEDS.mkdir(parents=True, exist_ok=True)
    for name, sync in SOURCES.items():
        path = FEEDS / f"{name}.json"
        try:
            previous = json.loads(path.read_text()) if path.is_file() else None
            feed = keep_past_games(sync(now), previous, now.date().isoformat())
        except (OSError, ValueError, KeyError, TypeError, IndexError, FeedError) as error:
            kept = "kept the last good copy" if path.is_file() else "no earlier copy to keep"
            print(f"::warning::{name} sync failed, {kept}: {error!r}", file=sys.stderr)
            continue
        path.write_text(json.dumps(feed, indent=2, ensure_ascii=False) + "\n")
        print(f"{name}: {len(feed['games'])} home games for {feed['season']}, {len(feed['standings'])} standings row(s)")


if __name__ == "__main__":
    main()
