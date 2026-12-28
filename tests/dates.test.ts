import { describe, expect, it } from "vitest";
import { DEFAULT_ALERT_PREFS, matchAlerts, pacificTomorrowIso } from "@/lib/alerts";
import { publishedBundles, upcomingBundles } from "@/lib/bundles";
import { catalog, featuredHolidayGames, upcomingGames } from "@/lib/catalog";
import { isIsoDate, pacificTodayIso } from "@/lib/format";
import { daysSince, standingIsStale } from "@/lib/standings";
import { catalogStats } from "@/lib/stats";
import { teamCards } from "@/lib/teams";
import { venueCards } from "@/lib/venue-index";

const games = catalog.games;
const midSeason = games[Math.floor(games.length / 2)].date;
const afterEverything = "2099-01-01";

describe("Pacific calendar day", () => {
  it("stays on the Seattle date after midnight UTC", () => {
    expect(pacificTodayIso(new Date("2026-12-29T03:00:00Z"))).toBe("2026-12-28");
    expect(pacificTomorrowIso(new Date("2026-12-29T03:00:00Z"))).toBe("2026-12-29");
  });

  it("crosses month ends and daylight saving changes", () => {
    expect(pacificTomorrowIso(new Date("2027-01-01T07:30:00Z"))).toBe("2027-01-01");
    expect(pacificTomorrowIso(new Date("2026-11-01T08:30:00Z"))).toBe("2026-11-02");
    expect(pacificTomorrowIso(new Date("2027-03-14T08:30:00Z"))).toBe("2027-03-15");
  });

  it("rejects malformed dates", () => {
    expect(isIsoDate("2026-12-28")).toBe(true);
    expect(isIsoDate("2026-13-40")).toBe(false);
    expect(isIsoDate("12/28/2026")).toBe(false);
  });
});

describe("played games stay out of upcoming views", () => {
  it("keeps today's game and drops yesterday's", () => {
    const upcoming = upcomingGames(midSeason);
    expect(upcoming.length).toBeGreaterThan(0);
    expect(upcoming.length).toBeLessThan(games.length);
    expect(upcoming.some((game) => game.date === midSeason)).toBe(true);
    expect(upcoming.every((game) => game.date >= midSeason)).toBe(true);
  });

  it("holds for holidays, weekend slates and stats", () => {
    for (const game of featuredHolidayGames(50, midSeason)) expect(game.date >= midSeason).toBe(true);
    for (const bundle of upcomingBundles(50, midSeason)) {
      expect(bundle.games.length).toBeGreaterThan(1);
      for (const game of bundle.games) expect(game.date >= midSeason).toBe(true);
    }
    const stats = catalogStats(2, midSeason);
    expect(stats.gameCount).toBe(upcomingGames(midSeason).length);
    expect(stats.byTeam.reduce((sum, row) => sum + row.count, 0)).toBe(stats.gameCount);
    expect(stats.dateFrom >= midSeason).toBe(true);
  });

  it("holds for alerts", () => {
    const now = new Date(`${midSeason}T20:00:00Z`);
    const hits = matchAlerts({ ...DEFAULT_ALERT_PREFS, priceUnder: 1000 }, [], {}, games, now);
    expect(hits.length).toBe(upcomingGames(midSeason).length);
  });

  it("keeps team and venue tiles when their season is over", () => {
    expect(teamCards(afterEverything).length).toBe(teamCards(midSeason).length);
    expect(teamCards(afterEverything).every((card) => card.gameCount === 0)).toBe(true);
    expect(venueCards(afterEverything).every((card) => card.gameCount === 0)).toBe(true);
    expect(venueCards(afterEverything).length).toBeGreaterThan(0);
  });

  it("returns empty, not broken, stats after the last game", () => {
    expect(catalogStats(2, afterEverything)).toMatchObject({ gameCount: 0, avgAtQty: 0, dateFrom: "" });
  });
});

describe("alerts", () => {
  const saved = games.find((game) => game.date > games[0].date)!;
  const dayBefore = new Date(Date.parse(`${saved.date}T20:00:00Z`) - 86_400_000);

  it("reminds only about saved games that are tomorrow", () => {
    const prefs = { ...DEFAULT_ALERT_PREFS, tomorrowSaved: true };
    expect(matchAlerts(prefs, [saved.id], {}, games, dayBefore).map((hit) => hit.game.id)).toEqual([saved.id]);
    expect(matchAlerts(prefs, [], {}, games, dayBefore)).toEqual([]);
  });

  it("flags rain for outdoor venues only", () => {
    const now = new Date(`${games[0].date}T12:00:00Z`);
    const wet = Object.fromEntries(
      games.map((game) => [game.date, { kind: "forecast" as const, label: "", detail: "80% chance of precip" }]),
    );
    const hits = matchAlerts({ ...DEFAULT_ALERT_PREFS, weatherRisk: true }, [], wet, games, now);
    expect(hits.length).toBeGreaterThan(0);
    expect(hits.some((hit) => hit.game.venue === "Climate Pledge Arena")).toBe(false);
  });
});

describe("weekend slates", () => {
  it("puts Thursday to Sunday together and leaves midweek out", () => {
    const base = games[0];
    const on = (date: string) => ({ ...base, id: date, date, specialTags: [] });
    const bundles = publishedBundles(["2027-01-06", "2027-01-07", "2027-01-10", "2027-01-11"].map(on));
    expect(bundles.map((bundle) => bundle.games.map((game) => game.date))).toEqual([
      ["2027-01-07", "2027-01-10"],
    ]);
  });
});

describe("standings age", () => {
  it("calls a snapshot old after two weeks", () => {
    expect(daysSince("2026-09-06", "2026-12-28")).toBe(113);
    expect(standingIsStale({ asOf: "2026-12-14" }, "2026-12-28")).toBe(false);
    expect(standingIsStale({ asOf: "2026-12-13" }, "2026-12-28")).toBe(true);
  });
});
