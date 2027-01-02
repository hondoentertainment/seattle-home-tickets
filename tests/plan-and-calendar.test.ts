import { describe, expect, it } from "vitest";
import { GET } from "@/app/api/calendar/route";
import { calendarPath, foldLine, gamesCalendar, googleCalendarUrl, webcalUrl } from "@/lib/calendar";
import { catalog } from "@/lib/catalog";
import { gameStart } from "@/lib/game-time";
import { buildPlan, parsePlanQuery, planQueryParams, type PlanOptions } from "@/lib/planner";
import { mergeStandings, standingsCatalog, type StandingRow } from "@/lib/standings";
import type { Game } from "@/lib/types";

const today = "2027-01-02";
const base: PlanOptions = { teams: [], days: [], count: 5, budget: 500, qty: 2 };
const unfold = (ics: string) => ics.replace(/\r\n /g, "");

describe("season planner", () => {
  it("stays in budget and never books two games on one day", () => {
    for (const budget of [0, 40, 150, 500, 2000]) {
      for (const count of [1, 4, 12]) {
        const plan = buildPlan(catalog.games, { ...base, budget, count }, {}, today);
        const dates = plan.picks.map((pick) => pick.game.date);
        expect(plan.total).toBeLessThanOrEqual(budget);
        expect(plan.total).toBe(plan.picks.reduce((sum, pick) => sum + pick.cost, 0));
        expect(new Set(dates).size).toBe(dates.length);
        expect(dates).toEqual([...dates].sort());
        expect(dates.every((date) => date >= today)).toBe(true);
      }
    }
  });

  it("keeps to the chosen clubs, days and dates", () => {
    const plan = buildPlan(
      catalog.games,
      { ...base, teams: ["Seattle Mariners"], days: [5, 6], from: "2027-04-01", to: "2027-06-30" },
      {},
      today,
    );
    expect(plan.picks).toHaveLength(5);
    for (const { game } of plan.picks) {
      expect(game.team).toBe("Seattle Mariners");
      expect(["Fri", "Sat"]).toContain(game.day);
      expect(game.date >= "2027-04-01" && game.date <= "2027-06-30").toBe(true);
    }
  });

  it("fills the asked-for number whenever the cheapest nights allow it", () => {
    const tight = buildPlan(catalog.games, { ...base, budget: 0 }, {}, today).cheapestTotal!;
    expect(buildPlan(catalog.games, { ...base, budget: tight }, {}, today).picks).toHaveLength(5);
    const short = buildPlan(catalog.games, { ...base, budget: tight - 1 }, {}, today);
    expect(short.picks.length).toBe(4);
    expect(short.cheapestTotal).toBe(tight);
  });

  it("swaps one game and keeps the rest", () => {
    const first = buildPlan(catalog.games, base, {}, today);
    const [gone, ...rest] = first.picks.map((pick) => pick.game.id);
    const next = buildPlan(catalog.games, base, { locked: rest, skipped: [gone] }, today);
    const ids = next.picks.map((pick) => pick.game.id);
    expect(ids).toHaveLength(5);
    expect(ids).not.toContain(gone);
    expect(ids).toEqual(expect.arrayContaining(rest));
  });

  it("says so when nothing matches", () => {
    const plan = buildPlan(catalog.games, { ...base, teams: ["Nobody"] }, {}, today);
    expect(plan).toMatchObject({ picks: [], total: 0, matching: 0, cheapestTotal: null });
  });

  it("round-trips a shared link, including any club", () => {
    const query = {
      teams: ["Seattle Kraken"], days: [0, 6], count: 3, budget: 250, qty: 4,
      from: "2027-02-01", to: "", locked: ["a"], skipped: ["b"],
    };
    expect(parsePlanQuery(planQueryParams(query))).toEqual(query);
    expect(parsePlanQuery(planQueryParams({ ...query, teams: [] })).teams).toEqual([]);
    expect(parsePlanQuery(new URLSearchParams("games=999&budget=-5&day=9&from=soon"))).toMatchObject({
      teams: null, days: [], count: 20, budget: 0, from: "",
    });
  });
});

describe("calendar", () => {
  const game: Game = { ...catalog.games[0], id: "x", date: "2027-07-10", timePt: "7:10 PM", opponent: "A, B; C" };
  const options = { name: "Test", origin: "https://example.com", checked: new Date("2027-01-02T00:00:00Z") };

  it("turns Pacific times into the right instant on both sides of daylight saving", () => {
    expect(gameStart({ date: "2027-07-10", timePt: "7:10 PM" })?.toISOString()).toBe("2027-07-11T02:10:00.000Z");
    expect(gameStart({ date: "2027-01-10", timePt: "12:30 PM" })?.toISOString()).toBe("2027-01-10T20:30:00.000Z");
    expect(gameStart({ date: "2027-03-14", timePt: "1:10 PM" })?.toISOString()).toBe("2027-03-14T20:10:00.000Z");
    expect(gameStart({ date: "2027-01-10", timePt: "TBD" })).toBeNull();
  });

  it("writes valid, escaped and folded events", () => {
    const ics = gamesCalendar([game], options);
    for (const line of ics.split("\r\n")) expect(new TextEncoder().encode(line).length).toBeLessThanOrEqual(75);
    expect(unfold(ics)).toContain("vs A\\, B\\; C");
    expect(ics).toContain("DTSTART:20270711T021000Z");
    expect(ics.endsWith("END:VCALENDAR\r\n")).toBe(true);
    expect(unfold(foldLine("é".repeat(100)))).toBe("é".repeat(100));
  });

  it("makes a game without a time an all-day event", () => {
    const ics = gamesCalendar([{ ...game, date: "2027-02-28", timePt: "TBD" }], options);
    expect(ics).toContain("DTSTART;VALUE=DATE:20270228");
    expect(ics).toContain("DTEND;VALUE=DATE:20270301");
  });

  it("serves one club's games, and refuses an empty request", async () => {
    const reply = GET(new Request(`https://example.com${calendarPath({ teams: ["Seattle Mariners"] }, true)}`));
    const ics = unfold(await reply.text());
    expect(reply.headers.get("content-type")).toContain("text/calendar");
    expect(reply.headers.get("content-disposition")).toContain("attachment");
    expect(ics).toContain("X-WR-CALNAME:Seattle Mariners home games");
    expect(ics.match(/BEGIN:VEVENT/g)).toHaveLength(
      catalog.games.filter((item) => item.team === "Seattle Mariners").length,
    );
    expect(GET(new Request("https://example.com/api/calendar")).status).toBe(400);
  });

  it("builds subscribe links", () => {
    const pick = { ids: ["x"] };
    expect(webcalUrl("https://example.com", pick)).toBe("webcal://example.com/api/calendar?id=x");
    expect(googleCalendarUrl("https://example.com", pick)).toContain(encodeURIComponent("webcal://example.com"));
  });
});

describe("league feed standings", () => {
  const row = (team: string, asOf: string) => ({ team, sport: "MLB", asOf }) as StandingRow;

  it("replaces the older row, keeps a newer one and adds new clubs", () => {
    const merged = mergeStandings(
      [row("A", "2026-09-06"), row("B", "2027-01-05")],
      [row("A", "2027-01-01"), row("B", "2027-01-01"), row("C", "2027-01-01")],
    );
    expect(merged.map((item) => `${item.team} ${item.asOf}`)).toEqual(["A 2027-01-01", "B 2027-01-05", "C 2027-01-01"]);
  });

  it("shows one Mariners row", () => {
    expect(standingsCatalog.rows.filter((item) => item.team === "Seattle Mariners")).toHaveLength(1);
  });
});
