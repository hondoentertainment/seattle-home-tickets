#!/usr/bin/env python3
"""Generate data/games.json from researched, published Seattle home schedules."""

from __future__ import annotations

import json
import unicodedata
from datetime import date, timedelta
from pathlib import Path
from statistics import median

AS_OF = "2026-09-06"


def dow(iso: str) -> str:
    y, m, d = map(int, iso.split("-"))
    return date(y, m, d).strftime("%a")


def et_to_pt(et: str) -> str:
    """Convert published ET clock times (e.g. '9:40p', '5:00p') to PT. ET-PT is always 3 hours."""
    et = et.strip().lower().replace(" ", "")
    ampm = "PM" if et.endswith("p") or et.endswith("pm") else "AM"
    core = et.rstrip("apm")
    hh, mm = core.split(":")
    h = int(hh)
    if ampm == "PM" and h != 12:
        h24 = h + 12
    elif ampm == "AM" and h == 12:
        h24 = 0
    else:
        h24 = h
    h24 -= 3
    if h24 < 0:
        h24 += 24
    out_ampm = "AM" if h24 < 12 else "PM"
    h12 = h24 % 12
    if h12 == 0:
        h12 = 12
    return f"{h12}:{mm} {out_ampm}"


def game(
    team: str,
    sport: str,
    iso: str,
    opponent: str,
    venue: str,
    time_pt: str,
    tv: str,
    each: int,
    notes: str,
    source: str,
    season: str,
    slug: str | None = None,
) -> dict:
    ymd = iso.replace("-", "")
    ident = slug or f"{team.split()[-1].lower()}-{sport.lower().replace(' ', '-')}-{ymd}"
    return {
        "id": ident,
        "date": iso,
        "day": dow(iso),
        "team": team,
        "sport": sport,
        "opponent": opponent,
        "venue": venue,
        "timePt": time_pt,
        "tv": tv,
        "estPriceEachUsd": each,
        "estPricePairUsd": each * 2,
        "priceNotes": notes,
        "source": source,
        "season": season,
    }


MID = "Estimated mid-tier pair (two seats). Not a live quote — secondary and official prices move daily."
PRO = MID + " Assumes lower-bowl / 200-level style inventory, not club or cheapest upper deck."
COLLEGE = MID + " Campus reserved seating, not student or premium club."
D2 = MID + " General reserved seating at a D-II venue."
# Reuse an existing per-seat figure for newly added rows. Do not research a new price.
CARRY = " Price estimate carried over from existing catalog rows for this team; not newly researched."

games: list[dict] = []

# --- Mariners remaining 2026 homes (season ends Sep 27) ---
m_src = "MLB.com / CBS Sports / Baseball-Reference 2026 Mariners schedule (as of 2026-09-06)"
m_note = PRO + " 2026 regular season ends Sep 27 at T-Mobile Park; no remaining homes after that."
for iso, opp, t, each in [
    ("2026-09-06", "Athletics", "1:10 PM", 38),
    ("2026-09-08", "Texas Rangers", "6:40 PM", 28),
    ("2026-09-09", "Texas Rangers", "1:10 PM", 32),
    ("2026-09-10", "Texas Rangers", "1:10 PM", 30),
    ("2026-09-22", "Houston Astros", "6:40 PM", 36),
    ("2026-09-23", "Houston Astros", "7:10 PM", 40),
    ("2026-09-24", "Los Angeles Angels", "6:40 PM", 32),
    ("2026-09-25", "Los Angeles Angels", "7:10 PM", 36),
    ("2026-09-26", "Los Angeles Angels", "6:40 PM", 42),
    ("2026-09-27", "Los Angeles Angels", "12:10 PM", 34),
]:
    games.append(
        game(
            "Seattle Mariners",
            "MLB",
            iso,
            opp,
            "T-Mobile Park",
            t,
            "ROOT Sports",
            each,
            m_note,
            m_src,
            "2026 MLB regular season (remaining homes; season ends Sep 27)",
        )
    )

# --- Mariners homes from the official schedule feed (scripts/sync-feeds.py) ---
# The feed has dates, times and opponents. Prices are carried over from the 2026
# estimates above, averaged by day: weekdays 33, Fri 36, Sat 42, Sun 36.
M_CARRIED = {"Fri": 36, "Sat": 42, "Sun": 36}
M_CARRIED_WEEKDAY = 33
FEEDS = Path(__file__).resolve().parents[1] / "data" / "feeds"


def feed_games(name: str) -> list[dict]:
    path = FEEDS / f"{name}.json"
    return json.loads(path.read_text())["games"] if path.is_file() else []


seeded = {g["id"] for g in games}
home_openers: set[str] = set()
for row in feed_games("mlb"):
    year = row["date"][:4]
    if not any(ident.startswith(f"mariners-mlb-{year}") for ident in seeded | home_openers):
        home_openers.add(row["id"])
    if row["id"] in seeded:
        continue
    each = M_CARRIED.get(dow(row["date"]), M_CARRIED_WEEKDAY)
    note = PRO + f" Carried over from the 2026 estimates by day of the week; {year} prices not researched."
    if row["id"] in home_openers:
        note += " Home openers usually cost more than this."
    games.append(
        game(
            "Seattle Mariners",
            "MLB",
            row["date"],
            row["opponent"],
            row["venue"],
            row["timePt"],
            "TBD",
            each,
            note,
            f"MLB Stats API {year} schedule (checked daily)",
            f"{year} MLB regular season",
            slug=row["id"],
        )
    )

# --- Seahawks full 2026 RS homes (Weeks 17–18 are road) ---
s_src = "Seahawks.com 2026 schedule release; ESPN NFL team schedule"
s_note = PRO + " Weeks 17 (at CAR) and 18 (at LAR) are away — no additional published homes."
for iso, opp, t, tv, each in [
    ("2026-09-09", "New England Patriots", "5:20 PM", "NBC", 185),
    ("2026-10-04", "Los Angeles Chargers", "1:25 PM", "CBS", 145),
    ("2026-10-11", "San Francisco 49ers", "1:25 PM", "FOX", 195),
    ("2026-10-25", "Kansas City Chiefs", "5:20 PM", "NBC", 220),
    ("2026-11-02", "Chicago Bears", "5:15 PM", "ESPN", 175),
    ("2026-11-08", "Arizona Cardinals", "1:25 PM", "FOX", 140),
    ("2026-12-07", "Dallas Cowboys", "5:15 PM", "ESPN", 210),
    ("2026-12-13", "New York Giants", "1:25 PM", "FOX", 135),
    ("2026-12-25", "Los Angeles Rams", "5:15 PM", "FOX", 250),
]:
    games.append(
        game(
            "Seattle Seahawks",
            "NFL",
            iso,
            opp,
            "Lumen Field",
            t,
            tv,
            each,
            s_note,
            s_src,
            "2026 NFL regular season (all published home games)",
        )
    )

# --- Kraken preseason homes ---
k_pre_src = "NHL.com/Kraken 2026-27 preseason schedule (Jun 24, 2026)"
games.append(
    game(
        "Seattle Kraken",
        "NHL",
        "2026-09-19",
        "Vancouver Canucks",
        "Climate Pledge Arena",
        "7:00 PM",
        "KHN",
        48,
        PRO + " Preseason.",
        k_pre_src,
        "2026-27 NHL preseason",
        "kraken-nhl-pre-20260919",
    )
)
games.append(
    game(
        "Seattle Kraken",
        "NHL",
        "2026-09-24",
        "Calgary Flames",
        "Climate Pledge Arena",
        "6:40 PM",
        "KHN",
        45,
        PRO + " Preseason.",
        k_pre_src,
        "2026-27 NHL preseason",
        "kraken-nhl-pre-20260924",
    )
)

# Kraken RS homes: date, opponent, ET clock from published schedule
# Finland Global Series (Nov 12 vs CAR in Helsinki) omitted — not Seattle.
k_rs_src = "Wikipedia 2026–27 Seattle Kraken season; Sports Brackets / NHL schedule release (Jul 2026). Finland Global Series excluded."
k_rs_et = [
    ("2026-10-04", "Calgary Flames", "8:00p", 125),
    ("2026-10-06", "Vegas Golden Knights", "9:40p", 130),
    ("2026-10-20", "Detroit Red Wings", "9:40p", 95),
    ("2026-10-22", "Utah Mammoth", "9:40p", 88),
    ("2026-10-24", "Minnesota Wild", "10:00p", 98),
    ("2026-10-28", "Toronto Maple Leafs", "10:00p", 140),
    ("2026-11-04", "Calgary Flames", "10:00p", 105),
    ("2026-11-07", "New York Rangers", "5:00p", 145),
    ("2026-11-19", "Vancouver Canucks", "9:40p", 135),
    ("2026-11-23", "Anaheim Ducks", "9:40p", 90),
    ("2026-11-25", "Chicago Blackhawks", "9:40p", 110),
    ("2026-11-28", "Edmonton Oilers", "10:00p", 150),
    ("2026-12-01", "Dallas Stars", "9:40p", 115),
    ("2026-12-03", "Dallas Stars", "9:40p", 112),
    ("2026-12-06", "Buffalo Sabres", "8:00p", 92),
    ("2026-12-10", "Washington Capitals", "9:30p", 118),
    ("2026-12-12", "Nashville Predators", "10:00p", 95),
    ("2026-12-22", "San Jose Sharks", "9:40p", 85),
    ("2026-12-29", "Philadelphia Flyers", "9:40p", 100),
    ("2027-01-02", "New York Islanders", "10:00p", 102),
    ("2027-01-03", "Vancouver Canucks", "8:00p", 138),
    ("2027-01-05", "Tampa Bay Lightning", "9:40p", 120),
    ("2027-01-12", "Florida Panthers", "9:40p", 122),
    ("2027-01-16", "San Jose Sharks", "10:00p", 86),
    ("2027-01-18", "Columbus Blue Jackets", "4:00p", 90),
    ("2027-01-31", "New Jersey Devils", "4:00p", 108),
    ("2027-02-03", "Montreal Canadiens", "9:40p", 125),
    ("2027-02-13", "St. Louis Blues", "10:00p", 95),
    ("2027-02-15", "Pittsburgh Penguins", "4:00p", 118),
    ("2027-02-17", "Ottawa Senators", "9:40p", 100),
    ("2027-02-22", "Boston Bruins", "9:40p", 145),
    ("2027-02-27", "Winnipeg Jets", "7:00p", 110),
    ("2027-03-11", "Los Angeles Kings", "9:40p", 115),
    ("2027-03-13", "Edmonton Oilers", "10:00p", 155),
    ("2027-03-15", "St. Louis Blues", "9:40p", 96),
    ("2027-03-19", "Colorado Avalanche", "10:00p", 140),
    ("2027-03-21", "Los Angeles Kings", "8:00p", 118),
    ("2027-03-23", "Vegas Golden Knights", "9:40p", 142),
    ("2027-03-25", "Anaheim Ducks", "9:40p", 92),
    ("2027-03-30", "Utah Mammoth", "9:40p", 90),
    ("2027-04-03", "Winnipeg Jets", "7:00p", 120),
]
assert len(k_rs_et) == 41, len(k_rs_et)
for iso, opp, et, each in k_rs_et:
    src = k_rs_src
    if iso == "2026-12-10" and opp == "Washington Capitals":
        src += (
            " Dec 10, 2026 vs Washington Capitals start time verified 6:30 PM PT"
            " on Climate Pledge Arena (Dec 8, 2026)."
        )
    games.append(
        game(
            "Seattle Kraken",
            "NHL",
            iso,
            opp,
            "Climate Pledge Arena",
            et_to_pt(et),
            "KHN / national TBD",
            each,
            PRO + " Weeknight homes generally 6:40 PM PT per club; times can flex for national TV.",
            src,
            "2026-27 NHL regular season (Seattle homes only; Finland Global Series omitted)",
        )
    )

# --- Sounders remaining MLS homes ---
snd_src = "SoundersFC / MLS 2026 schedule; Ticketmaster home listings (updated after original Nov 2025 release)"
for iso, opp, t, each, extra in [
    ("2026-09-23", "Real Salt Lake", "6:30 PM", 48, ""),
    ("2026-09-26", "Minnesota United FC", "5:30 PM", 52, ""),
    ("2026-10-01", "Sporting Kansas City", "6:30 PM", 46, ""),
    ("2026-10-17", "CF Montréal", "7:30 PM", 44, ""),
    ("2026-10-28", "Houston Dynamo FC", "7:30 PM", 45, ""),
    ("2026-11-07", "Los Angeles FC", "4:00 PM", 85, " Decision Day regular-season finale."),
]:
    games.append(
        game(
            "Seattle Sounders FC",
            "MLS",
            iso,
            opp,
            "Lumen Field",
            t,
            "Apple TV",
            each,
            PRO + extra,
            snd_src,
            "2026 MLS regular season (remaining homes through Decision Day)",
        )
    )

# --- Reign remaining NWSL homes ---
r_src = "ReignFC.com single-match tickets / 2026 schedule (as of 2026-09-06)"
for iso, opp, t, each in [
    ("2026-09-06", "San Diego Wave FC", "6:00 PM", 36),
    ("2026-09-12", "Bay FC", "5:00 PM", 38),
    ("2026-09-25", "Boston Legacy FC", "5:30 PM", 34),
    ("2026-10-02", "North Carolina Courage", "7:00 PM", 35),
    ("2026-11-01", "Orlando Pride", "2:00 PM", 42),
]:
    games.append(
        game(
            "Seattle Reign FC",
            "NWSL",
            iso,
            opp,
            "Lumen Field",
            t,
            "NWSL+/Ion TBD",
            each,
            PRO,
            r_src,
            "2026 NWSL regular season (remaining homes)",
        )
    )

# --- Storm remaining WNBA homes ---
st_src = "Storm.wnba.com 2026 regular-season schedule; Climate Pledge Arena listings"
for iso, opp, each in [
    ("2026-09-17", "Las Vegas Aces", 72),
    ("2026-09-23", "Dallas Wings", 42),
]:
    games.append(
        game(
            "Seattle Storm",
            "WNBA",
            iso,
            opp,
            "Climate Pledge Arena",
            "7:00 PM",
            "KONG / WNBA League Pass",
            each,
            PRO + " Regular season ends Sep 23 at home; playoffs not listed.",
            st_src,
            "2026 WNBA regular season (remaining homes)",
        )
    )

# --- UW Football remaining homes ---
uwf_src = "GoHuskies.com 2026 football schedule / kickoff announcements"
for iso, opp, t, tv, each, extra in [
    ("2026-09-06", "Washington State", "1:00 PM", "NBC", 95, " Boeing Apple Cup."),
    ("2026-09-12", "Utah State", "12:30 PM", "BTN", 45, ""),
    ("2026-09-19", "Eastern Washington", "4:15 PM", "BTN", 35, ""),
    ("2026-09-26", "Minnesota", "TBD", "TBD", 70, " Kickoff window announced ~12 days prior."),
    ("2026-10-09", "Iowa", "6:00 PM", "FOX or FS1", 85, ""),
    ("2026-11-07", "Penn State", "12:30 PM", "FS1", 110, " Homecoming / Purple Reign."),
    ("2026-11-21", "Indiana", "TBD", "TBD", 130, " Salute to Service / Senior Day. Kickoff TBA."),
]:
    games.append(
        game(
            "Washington Huskies",
            "NCAA Football",
            iso,
            opp,
            "Husky Stadium",
            t,
            tv,
            each,
            COLLEGE + extra,
            uwf_src,
            "2026 FBS regular season (all published homes)",
        )
    )

# --- UW Men's Basketball: non-conference homes, Holiday Classic, and dated Big Ten homes ---
# time_pt stays "TBD" for rows whose clock was not part of the Dec 8, 2026 update.
uwm_src = "GoHuskies.com 2026-27 men's basketball schedule (verified Dec 8, 2026)."
uwm_season = "2026-27 NCAA men's basketball (published non-conference homes, Holiday Classic, and dated Big Ten homes)"
for iso, opp, venue, time_pt, each, extra, slug in [
    ("2026-10-25", "Washington State (exhibition)", "Alaska Airlines Arena", "TBD", 22, " Exhibition.", "uw-mbb-exh-20261025"),
    ("2026-11-02", "Colgate", "Alaska Airlines Arena", "TBD", 28, "", "uw-mbb-20261102"),
    ("2026-11-09", "Mississippi Valley State", "Alaska Airlines Arena", "TBD", 22, "", "uw-mbb-20261109"),
    ("2026-11-19", "Utah Tech", "Alaska Airlines Arena", "TBD", 26, "", "uw-mbb-20261119"),
    ("2026-11-29", "Norfolk State", "Alaska Airlines Arena", "TBD", 28, "", "uw-mbb-20261129"),
    ("2026-12-08", "Southern Utah", "Alaska Airlines Arena", "7:00 PM", 26, "", "uw-mbb-20261208"),
    ("2026-12-13", "UCLA", "Alaska Airlines Arena", "5:00 PM", 28, CARRY, "uw-mbb-20261213"),
    ("2026-12-19", "Baylor", "Climate Pledge Arena", "7:00 PM", 75, " Seattle Holiday Classic; ticket includes SU vs WSU.", "uw-mbb-20261219"),
    ("2026-12-28", "Cornell", "Alaska Airlines Arena", "7:00 PM", 32, "", "uw-mbb-20261228"),
    ("2027-01-09", "Indiana", "Alaska Airlines Arena", "12:00 PM", 28, CARRY, "uw-mbb-20270109"),
    ("2027-01-13", "Nebraska", "Alaska Airlines Arena", "8:00 PM", 28, CARRY, "uw-mbb-20270113"),
    ("2027-01-20", "Northwestern", "Alaska Airlines Arena", "7:30 PM", 28, CARRY, "uw-mbb-20270120"),
    ("2027-01-30", "Rutgers", "Alaska Airlines Arena", "1:00 PM", 28, CARRY, "uw-mbb-20270130"),
    ("2027-02-10", "USC", "Alaska Airlines Arena", "7:30 PM", 28, CARRY, "uw-mbb-20270210"),
    ("2027-02-20", "Maryland", "Alaska Airlines Arena", "2:00 PM", 28, CARRY, "uw-mbb-20270220"),
    ("2027-02-23", "Illinois", "Alaska Airlines Arena", "7:00 PM", 28, CARRY, "uw-mbb-20270223"),
    ("2027-02-27", "Purdue", "Alaska Airlines Arena", "5:30 PM", 28, CARRY, "uw-mbb-20270227"),
    ("2027-03-06", "Oregon", "Alaska Airlines Arena", "7:00 PM", 28, CARRY, "uw-mbb-20270306"),
]:
    tip = " Tip times TBA." if time_pt == "TBD" else ""
    games.append(
        game(
            "Washington Huskies",
            "NCAA Men's Basketball",
            iso,
            opp,
            venue,
            time_pt,
            "BTN+/TBD",
            each,
            COLLEGE + extra + tip,
            uwm_src,
            uwm_season,
            slug,
        )
    )

# --- UW Women's Basketball published dated homes, including Big Ten ---
uww_src = "GoHuskies.com 2026-27 women's basketball schedule (verified Dec 8, 2026)."
uww_season = "2026-27 NCAA women's basketball (published dated homes, including Big Ten)"
for iso, opp, time_pt, each, extra, slug in [
    ("2026-12-10", "Southern", "7:00 PM", 20, CARRY, "uw-wbb-20261210"),
    ("2026-12-12", "Northern Colorado", "2:00 PM", 20, CARRY, "uw-wbb-20261212"),
    ("2026-12-17", "Santa Clara", "7:00 PM", 20, "", "uw-wbb-20261217"),
    ("2026-12-20", "Portland State", "2:00 PM", 20, CARRY, "uw-wbb-20261220"),
    ("2027-01-02", "Wisconsin", "2:00 PM", 20, CARRY, "uw-wbb-20270102"),
    ("2027-01-14", "Maryland", "6:00 PM", 20, CARRY, "uw-wbb-20270114"),
    ("2027-01-17", "Purdue", "2:00 PM", 20, CARRY, "uw-wbb-20270117"),
    ("2027-01-27", "Iowa", "6:00 PM", 20, CARRY, "uw-wbb-20270127"),
    ("2027-02-07", "Indiana", "3:00 PM", 20, CARRY, "uw-wbb-20270207"),
    ("2027-02-17", "Rutgers", "7:00 PM", 20, CARRY, "uw-wbb-20270217"),
    ("2027-02-25", "Oregon", "7:30 PM", 20, CARRY, "uw-wbb-20270225"),
    ("2027-02-28", "UCLA", "11:00 AM", 20, CARRY, "uw-wbb-20270228"),
]:
    games.append(
        game(
            "Washington Huskies",
            "NCAA Women's Basketball",
            iso,
            opp,
            "Alaska Airlines Arena",
            time_pt,
            "BTN+/TBD",
            each,
            COLLEGE + extra,
            uww_src,
            uww_season,
            slug,
        )
    )

# --- UW Volleyball remaining 2026 fall homes ---
uwv_src = "GoHuskies.com 2026 volleyball schedule"
for iso, opp, t, each in [
    ("2026-09-10", "Lipscomb", "7:00 PM", 16),
    ("2026-09-13", "Washington State", "2:00 PM", 20),
    ("2026-10-02", "Illinois", "7:00 PM", 18),
    ("2026-10-04", "Purdue", "2:00 PM", 18),
    ("2026-10-16", "Rutgers", "7:00 PM", 16),
    ("2026-10-18", "Indiana", "2:00 PM", 16),
    ("2026-10-30", "Iowa", "7:00 PM", 18),
    ("2026-11-01", "Maryland", "12:00 PM", 16),
    ("2026-11-06", "Northwestern", "7:00 PM", 16),
    ("2026-11-08", "Nebraska", "TBD", 32),
]:
    games.append(
        game(
            "Washington Huskies",
            "NCAA Volleyball",
            iso,
            opp,
            "Alaska Airlines Arena",
            t,
            "BTN+/TBD",
            each,
            COLLEGE,
            uwv_src,
            "2026 NCAA volleyball (remaining fall homes)",
        )
    )

# --- UW Men's Soccer remaining homes ---
for iso, opp, t, each in [
    ("2026-09-11", "Penn State", "7:30 PM", 15),
    ("2026-09-25", "Rutgers", "7:30 PM", 14),
    ("2026-10-02", "Wisconsin", "7:00 PM", 14),
    ("2026-10-10", "Northwestern", "7:00 PM", 14),
    ("2026-10-14", "Seattle U", "7:00 PM", 16),
    ("2026-10-30", "Maryland", "5:00 PM", 16),
]:
    games.append(
        game(
            "Washington Huskies",
            "NCAA Men's Soccer",
            iso,
            opp,
            "Husky Soccer Stadium",
            t,
            "BTN+/TBD",
            each,
            COLLEGE,
            "GoHuskies.com 2026 men's soccer schedule",
            "2026 NCAA men's soccer (remaining fall homes)",
        )
    )

# --- UW Women's Soccer remaining homes ---
for iso, opp, t, each in [
    ("2026-09-10", "Maryland", "8:00 PM", 14),
    ("2026-09-13", "Rutgers", "1:00 PM", 14),
    ("2026-10-03", "USC", "7:00 PM", 16),
    ("2026-10-08", "Iowa", "7:00 PM", 14),
    ("2026-10-11", "Penn State", "1:00 PM", 16),
    ("2026-10-30", "Oregon", "8:00 PM", 18),
]:
    games.append(
        game(
            "Washington Huskies",
            "NCAA Women's Soccer",
            iso,
            opp,
            "Husky Soccer Stadium",
            t,
            "BTN+/TBD",
            each,
            COLLEGE,
            "GoHuskies.com 2026 women's soccer schedule",
            "2026 NCAA women's soccer (remaining fall homes)",
        )
    )

# --- Seattle U Men's Basketball: non-conference homes, Holiday Classic, and dated WCC homes ---
# time_pt stays "TBD" for rows whose clock was not part of the Dec 8, 2026 update.
su_m_src = "GoSeattleU.com 2026-27 men's basketball schedule (verified Dec 8, 2026)."
su_m_season = "2026-27 NCAA men's basketball (published non-conference homes, Holiday Classic, and dated WCC homes)"
for iso, opp, venue, time_pt, each, extra, slug in [
    ("2026-11-07", "Portland State", "Redhawk Center", "TBD", 18, " Homecoming.", "su-mbb-20261107"),
    ("2026-11-11", "UTSA", "Redhawk Center", "TBD", 16, "", "su-mbb-20261111"),
    ("2026-11-14", "Idaho State", "Redhawk Center", "TBD", 16, "", "su-mbb-20261114"),
    ("2026-11-28", "UC Irvine", "Redhawk Center", "TBD", 20, "", "su-mbb-20261128"),
    ("2026-12-01", "Norfolk State", "Redhawk Center", "TBD", 16, "", "su-mbb-20261201"),
    ("2026-12-12", "Puget Sound", "Redhawk Center", "5:00 PM", 12, "", "su-mbb-20261212"),
    ("2026-12-15", "Austin Peay", "Redhawk Center", "7:00 PM", 16, "", "su-mbb-20261215"),
    ("2026-12-19", "Washington State", "Climate Pledge Arena", "4:30 PM", 45, " Seattle Holiday Classic (shared ticket with UW vs Baylor).", "su-mbb-20261219"),
    ("2026-12-22", "UC Davis", "Redhawk Center", "7:00 PM", 16, "", "su-mbb-20261222"),
    ("2027-01-02", "Loyola Marymount", "Redhawk Center", "7:00 PM", 16, " WCC." + CARRY, "su-mbb-20270102"),
    ("2027-01-06", "Pepperdine", "Redhawk Center", "7:00 PM", 16, " WCC." + CARRY, "su-mbb-20270106"),
    ("2027-01-13", "San Francisco", "Redhawk Center", "7:00 PM", 16, " WCC." + CARRY, "su-mbb-20270113"),
    ("2027-01-20", "San Diego", "Redhawk Center", "7:00 PM", 16, " WCC." + CARRY, "su-mbb-20270120"),
    ("2027-01-23", "Portland", "Redhawk Center", "7:00 PM", 16, " WCC." + CARRY, "su-mbb-20270123"),
    ("2027-02-06", "Saint Mary's", "Climate Pledge Arena", "8:30 PM", 16, " WCC." + CARRY, "su-mbb-20270206"),
    ("2027-02-16", "Santa Clara", "Climate Pledge Arena", "8:00 PM", 16, " WCC." + CARRY, "su-mbb-20270216"),
    ("2027-02-20", "Denver", "Redhawk Center", "7:00 PM", 16, " WCC." + CARRY, "su-mbb-20270220"),
]:
    games.append(
        game(
            "Seattle U Redhawks",
            "NCAA Men's Basketball",
            iso,
            opp,
            venue,
            time_pt,
            "WCC Network/TBD",
            each,
            COLLEGE + extra,
            su_m_src,
            su_m_season,
            slug,
        )
    )

# --- Seattle U Women's Basketball published homes (non-con + dated WCC) ---
# time_pt stays "TBD" for rows whose clock was not part of the Dec 8, 2026 update.
su_w_src = "GoSeattleU.com 2026-27 women's basketball schedule (verified Dec 8, 2026). WCC homes are dated."
for iso, opp, time_pt, each, extra in [
    ("2026-11-06", "UC Riverside", "TBD", 14, ""),
    ("2026-11-18", "Pacific Lutheran", "TBD", 10, ""),
    ("2026-11-25", "Weber State", "TBD", 14, ""),
    ("2026-11-29", "Montana", "TBD", 14, ""),
    ("2026-12-05", "North Texas", "TBD", 16, ""),
    ("2026-12-12", "Lewis & Clark", "1:00 PM", 10, ""),
    ("2026-12-18", "Portland State", "6:00 PM", 14, ""),
    ("2027-01-07", "Denver", "6:00 PM", 16, " WCC."),
    ("2027-01-09", "San Diego", "1:00 PM", 16, " WCC."),
    ("2027-01-21", "San Francisco", "6:00 PM", 16, " WCC."),
    ("2027-01-23", "Pepperdine", "1:00 PM", 16, " WCC."),
    ("2027-01-30", "Saint Mary's", "1:00 PM", 18, " WCC."),
    ("2027-02-11", "Santa Clara", "6:00 PM", 16, " WCC."),
    ("2027-02-13", "LMU", "1:00 PM", 16, " WCC."),
    ("2027-02-20", "Portland", "1:00 PM", 16, " WCC / I-5 rival."),
    ("2027-02-27", "Pacific", "1:00 PM", 16, " WCC regular-season home finale."),
]:
    games.append(
        game(
            "Seattle U Redhawks",
            "NCAA Women's Basketball",
            iso,
            opp,
            "Redhawk Center",
            time_pt,
            "WCC Network/TBD",
            each,
            COLLEGE + extra,
            su_w_src,
            "2026-27 NCAA women's basketball (all published dated homes, including WCC)",
        )
    )

# --- SPU Volleyball remaining 2026 fall homes ---
spu_v_src = "SPUFalcons.com 2026 women's volleyball schedule (Jul 29, 2026)"
for iso, opp, t, each in [
    ("2026-09-17", "Western Oregon", "7:00 PM", 10),
    ("2026-09-19", "Saint Martin's", "2:00 PM", 10),
    ("2026-09-26", "MSU Billings", "2:00 PM", 10),
    ("2026-10-08", "Simon Fraser", "7:00 PM", 10),
    ("2026-10-10", "Western Washington", "2:00 PM", 12),
    ("2026-10-29", "Central Washington", "7:00 PM", 10),
    ("2026-10-31", "Northwest Nazarene", "2:00 PM", 10),
    ("2026-11-12", "Alaska Fairbanks", "7:00 PM", 10),
    ("2026-11-14", "Alaska Anchorage", "2:00 PM", 12),
]:
    games.append(
        game(
            "Seattle Pacific Falcons",
            "NCAA Volleyball",
            iso,
            opp,
            "Royal Brougham Pavilion",
            t,
            "GNAC.tv",
            each,
            D2,
            spu_v_src,
            "2026 NCAA D-II volleyball (remaining fall homes)",
        )
    )

# --- SPU Men's Basketball published homes with confirmed opponents ---
spu_m_src = "SPUFalcons.com 2026-27 men's basketball schedule (verified Sep 6, 2026)"
for iso, opp, t, each in [
    ("2026-12-03", "Central Washington", "7:30 PM", 12),
    ("2026-12-05", "Northwest Nazarene", "2:00 PM", 12),
    ("2026-12-19", "Western Colorado", "3:00 PM", 10),
    ("2027-01-07", "Saint Martin's", "7:00 PM", 12),
    ("2027-01-09", "Western Oregon", "4:15 PM", 12),
    ("2027-01-28", "Simon Fraser", "5:15 PM", 12),
    ("2027-01-30", "Western Washington", "4:15 PM", 14),
    ("2027-02-13", "MSU Billings", "2:00 PM", 12),
    ("2027-02-18", "Alaska Fairbanks", "5:15 PM", 12),
    ("2027-02-20", "Alaska Anchorage", "4:15 PM", 12),
]:
    games.append(
        game(
            "Seattle Pacific Falcons",
            "NCAA Men's Basketball",
            iso,
            opp,
            "Royal Brougham Pavilion",
            t,
            "GNAC.tv",
            each,
            D2 + " GNAC home from official 2026-27 schedule page.",
            spu_m_src,
            "2026-27 NCAA D-II men's basketball (published homes with listed opponents)",
        )
    )

# --- SPU Women's Basketball published homes with confirmed opponents ---
spu_w_src = "SPUFalcons.com 2026-27 women's basketball schedule (verified Sep 6, 2026)"
for iso, opp, t, each in [
    ("2026-12-03", "Central Washington", "5:15 PM", 12),
    ("2026-12-05", "Northwest Nazarene", "4:15 PM", 12),
    ("2026-12-12", "George Fox", "3:00 PM", 10),
    ("2026-12-19", "Edmonds College", "12:30 PM", 10),
    ("2027-01-09", "MSU Billings", "2:00 PM", 12),
    ("2027-01-14", "Western Washington", "7:00 PM", 14),
    ("2027-01-16", "Simon Fraser", "2:00 PM", 12),
    ("2027-01-28", "Western Oregon", "7:30 PM", 12),
    ("2027-01-30", "Saint Martin's", "2:00 PM", 12),
    ("2027-02-18", "Alaska Fairbanks", "7:30 PM", 12),
    ("2027-02-20", "Alaska Anchorage", "2:00 PM", 12),
]:
    games.append(
        game(
            "Seattle Pacific Falcons",
            "NCAA Women's Basketball",
            iso,
            opp,
            "Royal Brougham Pavilion",
            t,
            "GNAC.tv",
            each,
            D2,
            spu_w_src,
            "2026-27 NCAA D-II women's basketball (published homes with listed opponents)",
        )
    )

# --- High school football: remaining published homes only (as of 2026-09-06) ---
HS = "Estimated general-admission HS ticket (not a reserved-box seat). Seattle Public Schools Metro football is digital-only (~$7–12). Private schools similar. Not a live quote."
odea_src = "ODea.org 2026 varsity football schedule (odea.org/athletics/fall-sports/football)"
ballard_src = "Ballard High School athletics (ballardhs.seattleschools.org) football schedule, updated as of 2026-09-04"
ec_src = "EastsideCatholic.org athletics football schedule (2026-27 varsity)"
roos_src = "MaxPreps Roosevelt 2026-27 football schedule at a glance (WIAA partner; vs Eastside Catholic Sep 18)"
rb_src = "EastsideCatholic.org lists Oct 30 at Southeast Athletic Complex vs Rainier Beach (Rainier Beach home)"
bel_src = "MaxPreps Bellevue 2026-27 football schedule at a glance; High School on SI Bellevue varsity schedule"

for iso, opp, venue, t, each, src, extra in [
    ("2026-09-25", "Rainier Beach", "West Seattle Stadium", "7:00 PM", 12, odea_src, ""),
    ("2026-10-02", "Seattle Prep", "West Seattle Stadium", "7:00 PM", 12, odea_src, ""),
    ("2026-10-09", "Lincoln (Seattle)", "West Seattle Stadium", "7:00 PM", 12, odea_src, " Homecoming."),
    ("2026-10-29", "West Seattle", "West Seattle Stadium", "7:00 PM", 12, odea_src, " Senior Night."),
]:
    games.append(
        game(
            "O'Dea Fighting Irish",
            "HS Football",
            iso,
            opp,
            venue,
            t,
            "NFHS Network",
            each,
            HS + extra,
            src,
            "2026 WIAA 3A Metro football (published remaining O'Dea homes at West Seattle Stadium)",
            slug=f"odea-hs-fb-{iso.replace('-', '')}",
        )
    )

for iso, opp, venue, t, extra in [
    ("2026-09-11", "O'Dea", "West Seattle Stadium", "7:00 PM", ""),
    ("2026-09-18", "Chief Sealth", "Northwest Athletic Complex", "7:00 PM", ""),
    ("2026-09-25", "Bishop Blanchet", "Northwest Athletic Complex", "7:00 PM", " Homecoming."),
    ("2026-10-01", "Rainier Beach", "Southeast Athletic Complex", "7:00 PM", ""),
    ("2026-10-16", "West Seattle", "Northwest Athletic Complex", "7:00 PM", ""),
    ("2026-10-22", "Seattle Prep", "West Seattle Stadium", "7:00 PM", ""),
    ("2026-10-31", "Roosevelt", "Northwest Athletic Complex", "12:00 PM", ""),
]:
    games.append(
        game(
            "Ballard Beavers",
            "HS Football",
            iso,
            opp,
            venue,
            t,
            "NFHS Network",
            8,
            HS + extra,
            ballard_src,
            "2026 WIAA 3A Metro football (Ballard remaining homes from the official school schedule)",
            slug=f"ballard-hs-fb-{iso.replace('-', '')}",
        )
    )

games.append(
    game(
        "Roosevelt Roughriders",
        "HS Football",
        "2026-09-18",
        "Eastside Catholic",
        "Northwest Athletic Complex",
        "7:00 PM",
        "NFHS Network",
        8,
        HS,
        roos_src,
        "2026 WIAA 3A Metro football (only remaining Roosevelt home dated on MaxPreps as of Sep 6)",
        slug="roosevelt-hs-fb-20260918",
    )
)

for iso, opp, extra in [
    ("2026-09-11", "Seattle Prep", ""),
    ("2026-09-25", "Chief Sealth", " Homecoming / Future Crusader Night."),
    ("2026-10-09", "Ballard", ""),
    ("2026-10-16", "O'Dea", " Senior Night."),
]:
    games.append(
        game(
            "Eastside Catholic Crusaders",
            "HS Football",
            iso,
            opp,
            "Eastside Catholic School",
            "7:00 PM",
            "NFHS Network",
            12,
            HS + extra,
            ec_src,
            "2026 WIAA 3A Metro football (published remaining homes on the Eastside Catholic campus in Sammamish)",
            slug=f"eastside-catholic-hs-fb-{iso.replace('-', '')}",
        )
    )

games.append(
    game(
        "Rainier Beach Vikings",
        "HS Football",
        "2026-10-30",
        "Eastside Catholic",
        "Southeast Athletic Complex",
        "7:00 PM",
        "NFHS Network",
        8,
        HS,
        rb_src,
        "2026 WIAA 3A Metro football (only remaining Rainier Beach home cross-listed on a published opponent schedule)",
        slug="rainier-beach-hs-fb-20261030",
    )
)

for iso, opp in [
    ("2026-09-18", "Lynden Christian"),
    ("2026-10-02", "Hazen"),
    ("2026-10-16", "Issaquah"),
]:
    games.append(
        game(
            "Bellevue Wolverines",
            "HS Football",
            iso,
            opp,
            "Bellevue High School Stadium",
            "7:00 PM",
            "NFHS Network",
            10,
            HS,
            bel_src,
            "2026 WIAA 3A/4A KingCo football (published remaining Bellevue homes)",
            slug=f"bellevue-hs-fb-{iso.replace('-', '')}",
        )
    )

# --- Other clubs: daily league feeds on top of the researched list above ---
# A feed row updates the researched game on the same date, or moves it when the
# same opponent was rescheduled. Ids stay, so saved lists keep working. Prices
# are never read from a feed: new games carry over the club's median estimate.
FEED_SEASONS = {
    "nhl": "{} NHL season",
    "seahawks": "{} NFL season",
    "storm": "{} WNBA regular season",
    "sounders": "{} MLS season",
    "reign": "{} NWSL regular season",
    "uw-football": "{} FBS season",
    "uw-mbb": "{} NCAA men's basketball",
    "uw-wbb": "{} NCAA women's basketball",
    "su-mbb": "{} NCAA men's basketball",
    "su-wbb": "{} NCAA women's basketball",
}
# These play spring to fall, so the calendar year names the season.
YEAR_SEASONS = {"storm", "sounders", "reign"}
MOVED_WITHIN_DAYS = 60


def same_club(a: str, b: str) -> bool:
    """'Washington State (exhibition)' is 'Washington State'; 'LMU' is not matched."""

    def plain(name: str) -> str:
        text = unicodedata.normalize("NFD", name.split(" (")[0])
        return "".join(c for c in text if c.isalnum()).lower()

    return plain(a) == plain(b)


def days_apart(a: str, b: str) -> int:
    return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)


def merge_feed(name: str) -> None:
    path = FEEDS / f"{name}.json"
    if not path.is_file():
        return
    feed = json.loads(path.read_text())
    rows = feed["games"]
    if not rows:
        return
    club = [g for g in games if g["team"] == feed["team"] and g["sport"] == feed["sport"]]
    regular = [g for g in club if "-pre-" not in g["id"] and "exhibition" not in g["opponent"]]
    each = round(median(g["estPriceEachUsd"] for g in regular))
    last_seeded = max(g["date"] for g in regular)
    by_date = {g["date"]: g for g in regular}
    dates = {row["date"] for row in rows}
    loose = [g for g in regular if g["date"] not in dates]
    source = f"{feed['source']} (checked daily)"
    opened: set[str] = set()
    for row in rows:
        known = by_date.get(row["date"])
        if known is None:
            known = next(
                (
                    g
                    for g in loose
                    if same_club(g["opponent"], row["opponent"])
                    and days_apart(g["date"], row["date"]) <= MOVED_WITHIN_DAYS
                ),
                None,
            )
            if known:
                loose.remove(known)
                known["date"], known["day"] = row["date"], dow(row["date"])
        if known:
            if row["timePt"] != "TBD":
                known["timePt"] = row["timePt"]
            if row["tv"] != "TBD":
                known["tv"] = row["tv"]
            # The researched venue wins. ESPN lists Seattle U's usual gym even for the
            # games the school has moved to Climate Pledge Arena.
            known["source"] += f"; {source}"
            continue
        year = row["date"][:4]
        season = year if name in YEAR_SEASONS else feed["season"]
        if name in YEAR_SEASONS and row["date"] > last_seeded and year not in opened:
            opened.add(year)
            if year > last_seeded[:4]:
                home_openers.add(row["id"])
        college = feed["sport"].startswith("NCAA")
        games.append(
            game(
                feed["team"],
                feed["sport"],
                row["date"],
                row["opponent"],
                row["venue"],
                row["timePt"],
                row["tv"],
                each,
                (COLLEGE if college else PRO)
                + " Carried over from this club's usual estimate; this game was not researched."
                + (" Conference games often cost more." if college else ""),
                source,
                FEED_SEASONS[name].format(season),
                slug=row["id"],
            )
        )
    # A researched game inside the feed's dates that the feed no longer lists was
    # cancelled or moved away. Games the feed has not reached yet stay.
    first, last = rows[0]["date"], rows[-1]["date"]
    for g in loose:
        if first < g["date"] < last and g["date"] > feed["asOf"]:
            games.remove(g)
            print(f"dropped {g['id']}: not in the {name} feed")


for feed_name in FEED_SEASONS:
    merge_feed(feed_name)

MEN_SPORTS = {
    "MLB",
    "NFL",
    "NHL",
    "MLS",
    "NCAA Football",
    "NCAA Men's Basketball",
    "NCAA Men's Soccer",
    "HS Football",
    "HS Men's Basketball",
}
WOMEN_SPORTS = {
    "NWSL",
    "WNBA",
    "NCAA Women's Basketball",
    "NCAA Women's Soccer",
    "NCAA Volleyball",
    "HS Women's Basketball",
    "PWHL",
}
# Touring / exhibit sports at Seattle venues. Include a game only when a
# published upcoming date + venue exists — do not invent. Gender is open.
EXHIBITION_SPORTS = {"Exhibition", "Touring"}


def holiday_weekend(iso: str) -> str | None:
    """Memorial Day and Labor Day weekends (Sat-Mon), and July 4th, in any year."""
    day = date.fromisoformat(iso)
    if (day.month, day.day) == (7, 4):
        return "July 4th"
    to_monday = {5: 2, 6: 1, 0: 0}.get(day.weekday())
    if to_monday is None:
        return None
    monday = day + timedelta(days=to_monday)
    if monday.month == 9 and monday.day <= 7:
        return "Labor Day weekend"
    if monday.month == 5 and monday.day >= 25:
        return "Memorial Day weekend"
    return None


def special_tags(g: dict) -> list[str]:
    iso = g["date"]
    tags: list[str] = []
    if g["id"] in home_openers:
        tags.append("Home Opener")
    if weekend := holiday_weekend(iso):
        tags.append(weekend)
    if "2026-11-22" <= iso <= "2026-11-29":
        tags.append("Thanksgiving week")
    if iso == "2026-12-25":
        tags.append("Christmas")
    if iso in {"2026-12-31", "2027-01-01", "2027-01-02", "2027-01-03"}:
        tags.append("New Year's")
    if iso == "2027-01-18":
        tags.append("MLK Day")
    if iso == "2027-02-15":
        tags.append("Presidents Day")
    if "Apple Cup" in g["priceNotes"] or (
        g["team"] == "Washington Huskies"
        and g["sport"] == "NCAA Football"
        and "Washington State" in g["opponent"]
    ):
        tags.append("Apple Cup")
    if "Homecoming" in g["priceNotes"]:
        tags.append("Homecoming")
    if "Holiday Classic" in g.get("priceNotes", "") and "Climate Pledge" in g.get("venue", ""):
        tags.append("Holiday Classic")
    if "Decision Day" in g["priceNotes"]:
        tags.append("Decision Day")
    rival_pairs = {
        ("Seattle Seahawks", "San Francisco 49ers"),
        ("Seattle Seahawks", "Los Angeles Rams"),
        ("Seattle Kraken", "Vancouver Canucks"),
        ("Seattle Kraken", "Edmonton Oilers"),
        ("Seattle Sounders FC", "Los Angeles FC"),
        ("Washington Huskies", "Washington State"),
    }
    if (g["team"], g["opponent"]) in rival_pairs:
        tags.append("Rivalry")
    if g["sport"] in EXHIBITION_SPORTS:
        tags.append("Exhibition / Touring")
    # unique preserve order
    seen: set[str] = set()
    out: list[str] = []
    for tag in tags:
        if tag not in seen:
            seen.add(tag)
            out.append(tag)
    return out


for g in games:
    if g["sport"] in MEN_SPORTS:
        g["gender"] = "men"
    elif g["sport"] in WOMEN_SPORTS:
        g["gender"] = "women"
    elif g["sport"] in EXHIBITION_SPORTS:
        g["gender"] = "open"
    else:
        g["gender"] = "open"
    g["specialTags"] = special_tags(g)

games.sort(key=lambda g: (g["date"], g["timePt"], g["team"]))

payload = {
    "asOf": AS_OF,
    "timezone": "America/Los_Angeles",
    "scope": "Seattle-area HOME games only, including large high-school football homes with published dates and venues. Away games, the Kraken Finland Global Series, unpublished HS conference/playoff brackets, and undated college basketball homes are excluded rather than invented. Touring / exhibit sports are included only when a Seattle venue date is published and still upcoming.",
    "priceDisclaimer": "All prices are unofficial mid-tier estimates for TWO seats researched as of early September 2026. They are not live marketplace quotes, face values, or a recommendation to buy. Always confirm on official club / Ticketmaster / secondary sites.",
    "sources": [
        "MLB.com, CBS Sports, Baseball-Reference — Mariners 2026",
        "MLB Stats API — Mariners schedule from 2027 on, checked daily",
        "NHL schedule — Kraken homes, checked daily",
        "ESPN schedules — Seahawks, Storm, Sounders, Reign, UW football and basketball, Seattle U basketball, checked daily",
        "Seahawks.com schedule release; ESPN NFL 2026",
        "NHL.com/Kraken schedule + preseason releases; Wikipedia 2026–27 Kraken season (Dec 10 vs Washington Capitals start verified Dec 8, 2026 on Climate Pledge Arena)",
        "SoundersFC / MLS / Ticketmaster 2026 home listings",
        "ReignFC.com 2026 single-match tickets",
        "Storm.wnba.com 2026 schedule; Climate Pledge Arena",
        "GoHuskies.com football, MBB, WBB, volleyball, soccer 2026/26-27 (men's and women's basketball home dates and tip times verified Dec 8, 2026)",
        "GoSeattleU.com 2026-27 basketball schedules (home dates and tip times verified Dec 8, 2026)",
        "SPUFalcons.com 2026 volleyball and 2026-27 basketball schedules",
        "ODea.org 2026 varsity football schedule",
        "Ballard High School athletics football schedule (as of 2026-09-04)",
        "EastsideCatholic.org 2026-27 varsity football schedule",
        "MaxPreps (WIAA partner) Roosevelt / Bellevue 2026-27 football schedule pages",
        "Seattle Public Schools digital athletic tickets / Metro League HomeTown box office",
    ],
    "omissions": [
        "Kraken vs Carolina, Nov 12, 2026 at Veikkaus Arena (Helsinki) — not a Seattle home",
        "Seahawks Weeks 17–18 (at Carolina, at Rams) — road games",
        "UW and Seattle U men's basketball conference homes — dated Big Ten and WCC Seattle homes are included (verified Dec 8, 2026). Away games and neutral-site tournaments, including the Las Vegas WCC Championship, remain omitted.",
        "UW women's basketball conference homes — dated Big Ten Seattle homes are included (verified Dec 8, 2026). Away games and the Las Vegas Big Ten Tournament remain omitted.",
        "SPU basketball tournament placeholders (GNAC / NCAA) without a listed opponent",
        "Completed 2026 homes before the remaining-season window except where the club slate is specified as full-season (Seahawks, Kraken)",
        "Garfield, Nathan Hale, Issaquah remaining 2026 football homes — MaxPreps 26-27 pages list week-1 results only; later dates unpublished",
        "O'Dea / Metro playoff and Gridiron XXXI (Husky Stadium Dec 5) placeholders without a listed opponent",
        "2026-27 high-school basketball homes — winter slates not dated yet",
        "Harlem Globetrotters 100 Year Tour at Climate Pledge Arena, Feb 1, 2026 — already played",
        "Harlem Globetrotters accesso ShoWare Center (Kent), Jan 30, 2026 — already played and not a Seattle city venue",
        "PWHL Seattle Torrent 2026–27 Climate Pledge homes — league schedule unpublished as of Sep 6, 2026",
        "Monster Jam / other motorsports — no published Seattle-city sports date in the remaining window",
        "FIFA World Cup 2026 at Lumen Field — tournament already completed",
    ],
    "games": games,
}

out = Path(__file__).resolve().parents[1] / "data" / "games.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(payload, indent=2) + "\n")
print(f"Wrote {len(games)} games to {out}")
from collections import Counter

print(Counter(g["team"] for g in games))
print(Counter(g["sport"] for g in games))
print(Counter(g["gender"] for g in games))
print(Counter(tag for g in games for tag in g["specialTags"]))
