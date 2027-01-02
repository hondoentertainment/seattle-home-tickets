import { describe, expect, it } from "vitest";
import standings from "@/data/standings.json";
import { catalog, venues } from "@/lib/catalog";
import { isIsoDate } from "@/lib/format";
import { promotionsCatalog } from "@/lib/promotions";
import { isRefreshStamp, refreshStamp } from "@/lib/refresh";
import { markFor } from "@/lib/teams";
import { ticketLinks } from "@/lib/tickets";

const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

describe("published catalog", () => {
  it("gives every game a unique id", () => {
    const ids = catalog.games.map((game) => game.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("has a real date, matching weekday and readable time on every game", () => {
    for (const game of catalog.games) {
      expect(isIsoDate(game.date), game.id).toBe(true);
      expect(DAYS[new Date(`${game.date}T12:00:00Z`).getUTCDay()], game.id).toBe(game.day);
      expect(game.timePt, game.id).toMatch(/^(\d{1,2}:\d{2} (AM|PM)|TBD)/);
    }
  });

  it("stays in date order, which the date range on Stats relies on", () => {
    const dates = catalog.games.map((game) => game.date);
    expect(dates).toEqual([...dates].sort());
  });

  it("lists a second game on one day only for a doubleheader", () => {
    const keys = catalog.games.map((game) => `${game.team}|${game.sport}|${game.date}|${game.id.match(/-g\d$/)?.[0] ?? ""}`);
    expect(new Set(keys).size).toBe(keys.length);
  });

  it("has a venue profile, a team tile and an official link for every game", () => {
    for (const game of catalog.games) {
      const venue = venues[game.venue];
      expect(venue, game.venue).toBeDefined();
      expect(markFor(game.team, game.sport), game.team).toBeDefined();
      expect(ticketLinks(game, venue)[0].kind, game.team).toBe("official");
    }
  });

  it("prices a pair at twice the single estimate", () => {
    for (const game of catalog.games) {
      expect(game.estPriceEachUsd, game.id).toBeGreaterThan(0);
      expect(game.estPricePairUsd, game.id).toBe(game.estPriceEachUsd * 2);
    }
  });
});

describe("promotions, standings and refresh stamp", () => {
  it("points every promo at a game on the same date and team", () => {
    const byId = new Map(catalog.games.map((game) => [game.id, game]));
    for (const promo of promotionsCatalog.promotions) {
      const game = byId.get(promo.gameId);
      expect(game, promo.id).toBeDefined();
      expect(game?.date, promo.id).toBe(promo.date);
      expect(game?.team, promo.id).toBe(promo.team);
    }
  });

  it("cites a source and a date for every standings row", () => {
    for (const row of standings.rows) {
      expect(isIsoDate(row.asOf), row.id).toBe(true);
      expect(row.sourceUrl, row.id).toMatch(/^https:\/\//);
    }
  });

  it("has a valid stamp for this catalog", () => {
    expect(isRefreshStamp(refreshStamp)).toBe(true);
    expect(refreshStamp.catalogAsOf).toBe(catalog.asOf);
  });
});
