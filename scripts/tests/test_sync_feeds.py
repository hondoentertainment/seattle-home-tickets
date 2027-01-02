"""Checks for scripts/sync-feeds.py that need no network."""

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "sync-feeds.py"
spec = importlib.util.spec_from_file_location("sync_feeds", SCRIPT)
sync = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = sync  # dataclasses look the module up by name
spec.loader.exec_module(sync)


def mlb_game(day: str, utc: str, home: int = 136, **extra) -> dict:
    game = {
        "gameType": "R",
        "officialDate": day,
        "gameDate": utc,
        "gameNumber": 1,
        "status": {"detailedState": "Scheduled", "startTimeTBD": False},
        "teams": {"home": {"team": {"id": home}}, "away": {"team": {"name": "Texas Rangers"}}},
        "venue": {"name": "T-Mobile Park"},
    }
    game.update(extra)
    return game


def schedule(*games: dict) -> dict:
    filler = [mlb_game(f"2027-0{4 + i // 28}-{i % 28 + 1:02d}", f"2027-0{4 + i // 28}-{i % 28 + 1:02d}T20:10:00Z") for i in range(75)]
    return {"dates": [{"games": [*filler, *games]}]}


def standings(wins=76, losses=86, played=162) -> dict:
    return {"records": [{"division": {"nameShort": "AL West"}, "teamRecords": [{
        "team": {"id": 136}, "gamesPlayed": played, "divisionRank": "3", "gamesBack": "5.0",
        "leagueRecord": {"wins": wins, "losses": losses, "pct": ".469"},
        "streak": {"streakCode": "W2"}, "records": {"splitRecords": [{"type": "lastTen", "wins": 6, "losses": 4}]},
    }]}]}


class MlbSchedule(unittest.TestCase):
    def find(self, day: str, payload: dict) -> list[dict]:
        return [g for g in sync.parse_mlb_games(payload, 2027) if g["date"] == day]

    def test_late_games_keep_the_seattle_date_and_time(self):
        game = mlb_game("2027-09-01", "2027-09-02T02:10:00Z")
        self.assertEqual(self.find("2027-09-01", schedule(game))[0]["timePt"], "7:10 PM")

    def test_road_postponed_and_neutral_site_games_are_left_out(self):
        payload = schedule(
            mlb_game("2027-09-01", "2027-09-02T02:10:00Z", home=140),
            mlb_game("2027-09-01", "2027-09-02T02:10:00Z", status={"detailedState": "Postponed"}),
            mlb_game("2027-09-01", "2027-09-02T02:10:00Z", venue={"name": "Tokyo Dome"}),
        )
        self.assertEqual(self.find("2027-09-01", payload), [])

    def test_doubleheader_games_get_their_own_ids(self):
        payload = schedule(
            mlb_game("2027-09-01", "2027-09-01T20:10:00Z"),
            mlb_game("2027-09-01", "2027-09-02T02:10:00Z", gameNumber=2),
        )
        self.assertEqual([g["id"] for g in self.find("2027-09-01", payload)],
                         ["mariners-mlb-20270901", "mariners-mlb-20270901-g2"])

    def test_unset_times_are_tbd(self):
        game = mlb_game("2027-09-01", "2027-09-01T10:33:00Z", status={"detailedState": "Scheduled", "startTimeTBD": True})
        self.assertEqual(self.find("2027-09-01", schedule(game))[0]["timePt"], "TBD")

    def test_a_partial_schedule_is_refused(self):
        with self.assertRaises(sync.FeedError):
            sync.parse_mlb_games({"dates": [{"games": [mlb_game("2027-09-01", "2027-09-02T02:10:00Z")]}]}, 2027)


class MlbStandings(unittest.TestCase):
    def test_reads_the_final_record(self):
        row = sync.parse_mlb_standing(standings(), 2026, "2026-12-29")
        self.assertEqual((row["recordLabel"], row["positionLabel"], row["final"]), ("76–86", "3rd in AL West", True))

    def test_waits_for_the_first_game(self):
        self.assertIsNone(sync.parse_mlb_standing(standings(0, 0, 0), 2027, "2027-02-01"))

    def test_refuses_a_record_that_does_not_add_up(self):
        with self.assertRaises(sync.FeedError):
            sync.parse_mlb_standing(standings(70, 86, 162), 2026, "2026-12-29")


def espn_game(utc: str, venue: str | None = "Alaska Airlines Arena", home: int = 264, **extra) -> dict:
    contest = {
        "status": {"type": {"name": "STATUS_SCHEDULED"}},
        "competitors": [
            {"homeAway": "home", "team": {"id": str(home), "displayName": "Washington Huskies", "location": "Washington"}},
            {"homeAway": "away", "team": {"id": "356", "displayName": "Illinois Fighting Illini", "location": "Illinois"}},
        ],
        "venue": {"fullName": venue} if venue else {},
        "broadcasts": [{"media": {"shortName": "FS1"}}],
    }
    return {"date": utc, "timeValid": True, "competitions": [contest], **extra}


def espn_table(name: str, club: str, stats: dict, season: int = 2026) -> dict:
    entry = {"team": {"id": club}, "stats": [{"name": k, "displayValue": v} for k, v in stats.items()]}
    other = {"team": {"id": "1"}, "stats": []}
    return {"children": [{"name": name, "standings": {"season": season, "seasonDisplayName": str(season), "entries": [other, entry, other]}}]}


class EspnFeeds(unittest.TestCase):
    club = sync.CLUBS["uw-mbb"]

    def test_reads_a_home_game_on_its_pacific_date(self):
        [game] = sync.parse_espn_games({"events": [espn_game("2027-02-24T03:00Z")]}, self.club)
        self.assertEqual((game["date"], game["timePt"], game["opponent"], game["tv"]),
                         ("2027-02-23", "7:00 PM", "Illinois", "FS1"))

    def test_leaves_out_road_games_and_games_outside_seattle(self):
        events = [espn_game("2027-02-24T03:00Z", home=356), espn_game("2026-12-23T01:40Z", "Independence Stadium"),
                  espn_game("2027-02-24T03:00Z", None)]
        self.assertEqual(sync.parse_espn_games({"events": events}, self.club), [])

    def test_an_unset_time_keeps_its_date(self):
        [game] = sync.parse_espn_games({"events": [espn_game("2027-02-24T05:00Z", timeValid=False)]}, self.club)
        self.assertEqual((game["date"], game["timePt"]), ("2027-02-24", "TBD"))

    def test_soccer_records_are_wins_draws_losses(self):
        table = espn_table("Western Conference", "9726", {"overall": "12-10-12", "wins": "12", "points": "46", "rank": "8"})
        row = sync.parse_espn_standing(table, sync.CLUBS["sounders"], "2027-01-02")
        self.assertEqual((row["draws"], row["losses"], row["final"]), (10, 12, True))

    def test_points_that_do_not_match_are_refused(self):
        table = espn_table("Western Conference", "9726", {"overall": "12-10-12", "wins": "12", "points": "40", "rank": "8"})
        with self.assertRaises(sync.FeedError):
            sync.parse_espn_standing(table, sync.CLUBS["sounders"], "2027-01-02")

    def test_waits_for_the_first_game(self):
        table = espn_table("Western Conference", "9726", {"overall": "0-0-0", "wins": "0", "points": "0", "rank": "12"})
        self.assertIsNone(sync.parse_espn_standing(table, sync.CLUBS["sounders"], "2027-01-02"))


class NhlStandings(unittest.TestCase):
    def row(self, **extra):
        return {"standings": [{
            "teamAbbrev": {"default": "SEA"}, "gamesPlayed": 38, "wins": 16, "losses": 15, "otLosses": 7, "points": 39,
            "seasonId": 20262027, "divisionName": "Pacific", "conferenceName": "Western", "divisionSequence": 6,
            "streakCode": "L", "streakCount": 1, "l10Wins": 2, "l10Losses": 3, "l10OtLosses": 5, **extra}]}

    def test_reads_the_record(self):
        row = sync.parse_nhl_standing(self.row(), "2027-01-02")
        self.assertEqual((row["recordLabel"], row["positionLabel"], row["season"]), ("16–15–7", "6th in Pacific · 39 pts", "2026-27"))

    def test_refuses_points_that_do_not_add_up(self):
        with self.assertRaises(sync.FeedError):
            sync.parse_nhl_standing(self.row(points=41), "2027-01-02")


class Files(unittest.TestCase):
    def test_a_failed_source_keeps_the_last_good_file(self):
        def broken(_now):
            raise OSError("offline")

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "mlb.json"
            path.write_text(json.dumps({"asOf": "2026-12-29", "games": []}))
            with mock.patch.object(sync, "FEEDS", Path(folder)), mock.patch.object(sync, "SOURCES", {"mlb": broken}):
                sync.main()
            self.assertEqual(json.loads(path.read_text())["asOf"], "2026-12-29")

    def test_last_season_stays_on_file(self):
        def games(*days):
            return {"games": [{"id": day, "date": day} for day in days]}

        merged = sync.keep_past_games(games("2028-03-30", "2028-06-01"), games("2027-09-19", "2028-04-02"), "2028-05-01")
        # April 2 was postponed: it is inside the new list's dates and no longer on it.
        self.assertEqual([g["date"] for g in merged["games"]], ["2027-09-19", "2028-03-30", "2028-06-01"])

    def test_losing_most_upcoming_games_is_refused(self):
        before = {"games": [{"id": str(n), "date": f"2027-06-0{n}"} for n in range(1, 9)]}
        with self.assertRaises(sync.FeedError):
            sync.keep_past_games({"games": before["games"][:3]}, before, "2027-05-01")


if __name__ == "__main__":
    unittest.main()
