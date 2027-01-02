"""Checks for scripts/sync-feeds.py that need no network."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "sync-feeds.py"
spec = importlib.util.spec_from_file_location("sync_feeds", SCRIPT)
sync = importlib.util.module_from_spec(spec)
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
        new = {"games": [{"date": "2028-03-30"}]}
        old = {"games": [{"date": "2027-09-19"}, {"date": "2028-03-29"}]}
        self.assertEqual([g["date"] for g in sync.keep_past_seasons(new, old)["games"]], ["2027-09-19", "2028-03-30"])


if __name__ == "__main__":
    unittest.main()
