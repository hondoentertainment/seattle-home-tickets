import { afterEach, describe, expect, it, vi } from "vitest";
import { catalog } from "@/lib/catalog";
import { filterGames } from "@/lib/filter-games";
import { estimateSpread, priceBandId } from "@/lib/price-band";
import { clampQty, estimateForQty } from "@/lib/quantity";
import { normalizeSavedIds, savedUserKey, unionSavedIds } from "@/lib/saved-ids";
import { ticketLinks } from "@/lib/tickets";
import { arrivalSuggestion } from "@/lib/trip-kit";
import { EMPTY_STATE, explorerStateToParams, parseExplorerState, shareUrl } from "@/lib/url-state";
import { climatologyFor, weatherForDate } from "@/lib/weather";

const games = catalog.games;
const all = { ...EMPTY_STATE, mine: false, from: games[0].date };

afterEach(() => vi.unstubAllGlobals());

describe("filters", () => {
  it("starts at today when no From date is set", () => {
    vi.useFakeTimers({ now: new Date("2099-01-01T20:00:00Z") });
    expect(filterGames(games, { ...all, from: "" }, "")).toEqual([]);
    vi.useRealTimers();
    expect(filterGames(games, all, "")).toHaveLength(games.length);
  });

  it("searches without caring about case or outer spaces", () => {
    const hits = filterGames(games, all, "  KRAKEN ");
    expect(hits.length).toBeGreaterThan(0);
    expect(hits).toEqual(filterGames(games, all, "kraken"));
  });

  it("combines filters and lets a team filter override pinned teams", () => {
    const team = "Seattle Kraken";
    const hits = filterGames(games, { ...all, mine: true, teams: [team] }, "", ["Seattle Mariners"]);
    expect(hits.length).toBeGreaterThan(0);
    expect(hits.every((game) => game.team === team)).toBe(true);
    const pinned = filterGames(games, { ...all, mine: true }, "", ["Seattle Mariners"]);
    expect(pinned.every((game) => game.team === "Seattle Mariners")).toBe(true);
  });

  it("limits to saved games and to the end date", () => {
    const [first] = games;
    expect(filterGames(games, { ...all, ids: [first.id], selectedOnly: true }, "")).toEqual([first]);
    expect(filterGames(games, { ...all, to: first.date }, "").every((game) => game.date === first.date)).toBe(true);
  });
});

describe("shared links", () => {
  it("round-trips every filter, including names with commas and apostrophes", () => {
    const state = {
      ...EMPTY_STATE,
      q: "apple cup",
      teams: ["O'Dea Fighting Irish", "Comma, Team"],
      sports: ["NHL"],
      months: ["2027-01"],
      genders: ["women" as const],
      from: "2027-01-01",
      to: "2027-02-01",
      ids: [games[0].id],
      selectedOnly: true,
      mine: false,
      qty: 4,
    };
    expect(parseExplorerState(new URLSearchParams(explorerStateToParams(state).toString()))).toEqual(state);
  });

  it("opens a damaged link instead of crashing", () => {
    expect(parseExplorerState(new URLSearchParams("teams=100%25&gender=robots&qty=abc"))).toMatchObject({
      teams: ["100%"],
      genders: [],
      qty: 2,
    });
  });

  it("falls back to a short link when the full one is too long", () => {
    vi.stubGlobal("window", { location: { origin: "https://example.test", pathname: "/" } });
    const url = shareUrl({ ...EMPTY_STATE, q: "x".repeat(2000), ids: [games[0].id] });
    expect(url.length).toBeLessThan(1800);
    expect(url).toContain(games[0].id);
  });
});

describe("saved games", () => {
  it("drops unknown, repeated and malformed ids", () => {
    const [a, b] = games;
    expect(normalizeSavedIds([a.id, a.id, "nope", 7, b.id])).toEqual([a.id, b.id]);
    expect(normalizeSavedIds("nope")).toEqual([]);
    expect(unionSavedIds([a.id], [b.id, a.id])).toEqual([a.id, b.id]);
  });

  it("keys an account by id first, then lower-cased email", () => {
    expect(savedUserKey({ id: "1", email: "A@B.C" })).toBe("google:1");
    expect(savedUserKey({ email: " A@B.C " })).toBe("email:a@b.c");
    expect(savedUserKey(undefined)).toBeNull();
  });
});

describe("prices, tickets and trip advice", () => {
  it("keeps quantity between 1 and 19", () => {
    expect([0, 1, 19, 99, "3", "x", null].map(clampQty)).toEqual([1, 1, 19, 19, 3, 2, 2]);
    expect(estimateForQty(40, 3)).toBe(120);
  });

  it("brackets the estimate and picks the right band at the edges", () => {
    const { low, high } = estimateSpread(100);
    expect([low, high]).toEqual([75, 135]);
    expect([39, 40, 79, 80].map(priceBandId)).toEqual(["value", "mid", "mid", "premium"]);
  });

  it("escapes the matchup in marketplace searches and carries the quantity", () => {
    const link = ticketLinks(games[0], undefined, 3).find((item) => item.label === "SeatGeek")!;
    const url = new URL(link.href);
    expect(url.searchParams.get("search")).toContain(games[0].opponent);
    expect(url.searchParams.get("qty")).toBe("3");
  });

  it("works out arrival times across noon and handles TBD", () => {
    const nfl = { ...games[0], sport: "NFL", timePt: "1:05 PM" };
    expect(arrivalSuggestion(nfl)).toContain("11:35 AM");
    expect(arrivalSuggestion({ ...nfl, timePt: "TBD" })).toContain("TBD");
  });

  it("uses the forecast when it covers the day and says so when it does not", () => {
    const forecast = { dates: ["2026-12-30"], highs: [45.6], lows: [38.2], precip: [70], wind: [12.4] };
    expect(weatherForDate("2026-12-30", forecast)).toMatchObject({ kind: "forecast" });
    expect(weatherForDate("2027-02-01", forecast)).toEqual(climatologyFor("2027-02-01"));
    expect(climatologyFor("2027-02-01").label).toContain("not a live forecast");
  });
});
