import { pacificTodayIso, parseIsoDate } from "@/lib/format";
import { promotionsCatalog } from "@/lib/promotions";
import { clampQty, estimateForQty } from "@/lib/quantity";
import type { Game } from "@/lib/types";

export type PlanOptions = {
  teams: readonly string[];
  /** 0 is Sunday. Empty means any day. */
  days: readonly number[];
  count: number;
  /** For the whole plan and the whole group, in dollars. */
  budget: number;
  qty: number;
  from?: string;
  to?: string;
};

export type PlanPick = { game: Game; cost: number; reasons: string[] };

export type Plan = {
  picks: PlanPick[];
  total: number;
  /** Games that fit the teams, days and dates, before the budget. */
  matching: number;
  /** Least the asked-for number of games can cost, when that is over budget. */
  cheapestTotal: number | null;
};

export const MAX_PLAN_GAMES = 20;

const promoByGame = new Map(
  promotionsCatalog.promotions
    .filter((promo) => promo.category !== "ticket-offer")
    .map((promo) => [promo.gameId, promo.title]),
);

const weekday = (iso: string) => new Date(`${iso}T12:00:00Z`).getUTCDay();

export function planCandidates(
  games: readonly Game[],
  options: Pick<PlanOptions, "teams" | "days" | "from" | "to">,
  today = pacificTodayIso(),
): Game[] {
  return games.filter(
    (game) =>
      game.date >= today &&
      (!options.from || game.date >= options.from) &&
      (!options.to || game.date <= options.to) &&
      (!options.teams.length || options.teams.includes(game.team)) &&
      (!options.days.length || options.days.includes(weekday(game.date))),
  );
}

/** Cost of the cheapest `count` games on different days, or null if there are too few days. */
function cheapest(games: readonly Game[], count: number, qty: number): number | null {
  if (count <= 0) return 0;
  const byDay = new Map<string, number>();
  for (const game of games) {
    const cost = estimateForQty(game.estPriceEachUsd, qty);
    byDay.set(game.date, Math.min(cost, byDay.get(game.date) ?? Infinity));
  }
  if (byDay.size < count) return null;
  return [...byDay.values()]
    .sort((a, b) => a - b)
    .slice(0, count)
    .reduce((sum, cost) => sum + cost, 0);
}

function interest(game: Game): number {
  return (
    (promoByGame.has(game.id) ? 6 : 0) +
    (game.specialTags.includes("Rivalry") ? 5 : 0) +
    (game.specialTags.some((tag) => tag !== "Rivalry") ? 4 : 0) -
    game.estPriceEachUsd / 40
  );
}

const daysBetween = (a: string, b: string) => Math.abs(parseIsoDate(b) - parseIsoDate(a)) / 86_400_000;

/** Days between nights if they were spread evenly over the games on offer. */
function idealSpacing(games: readonly Game[], count: number): number {
  if (games.length < 2) return 1;
  const dates = games.map((game) => game.date).sort();
  return Math.min(45, Math.max(3, daysBetween(dates[0], dates[dates.length - 1]) / count));
}

/** Prefers a mix of clubs and nights spread out over the season. */
function fit(game: Game, chosen: readonly Game[], spacing: number): number {
  let score = interest(game);
  for (const other of chosen) {
    if (other.team === game.team) score -= 4;
    if (other.team === game.team && other.opponent === game.opponent) score -= 4;
    const gap = daysBetween(other.date, game.date);
    if (gap < spacing) score -= 8 * (1 - gap / spacing);
  }
  return score;
}

function reasonsFor(game: Game, chosen: readonly Game[], pool: readonly Game[]): string[] {
  const reasons: string[] = [];
  const promo = promoByGame.get(game.id);
  if (promo) reasons.push(promo);
  for (const tag of game.specialTags) if (tag !== promo) reasons.push(tag);
  const teams = new Set(chosen.map((other) => other.team));
  if (teams.size > 1 && chosen.filter((other) => other.team === game.team).length === 1) {
    reasons.push("Adds another club to the mix");
  }
  // Openers carry an ordinary estimate but usually cost more, so never call one cheap.
  const prices = pool.filter((other) => other.team === game.team).map((other) => other.estPriceEachUsd);
  const low = Math.min(...prices);
  const atLow = prices.filter((price) => price === low).length;
  if (game.estPriceEachUsd === low && atLow <= prices.length / 3 && !game.specialTags.includes("Home Opener")) {
    reasons.push("One of this club's cheapest nights");
  }
  return reasons.length ? reasons.slice(0, 3) : ["Fits your days and budget"];
}

/**
 * Picks nights that fit the free days and stay inside the budget.
 * `locked` games stay in the plan, `skipped` ones are never offered.
 * The same inputs always give the same plan, so a link reopens it.
 */
export function buildPlan(
  games: readonly Game[],
  options: PlanOptions,
  { locked = [], skipped = [] }: { locked?: readonly string[]; skipped?: readonly string[] } = {},
  today = pacificTodayIso(),
): Plan {
  const qty = clampQty(options.qty);
  const count = Math.max(1, Math.min(MAX_PLAN_GAMES, Math.round(options.count) || 1));
  const matching = planCandidates(games, options, today);
  const open = matching.filter((game) => !skipped.includes(game.id));
  const cost = (game: Game) => estimateForQty(game.estPriceEachUsd, qty);

  const spacing = idealSpacing(open, count);

  const chosen: Game[] = [];
  let left = options.budget;
  const days = new Set<string>();
  function take(game: Game) {
    chosen.push(game);
    days.add(game.date);
    left -= cost(game);
  }
  for (const game of open) {
    if (locked.includes(game.id) && !days.has(game.date) && cost(game) <= left && chosen.length < count) {
      take(game);
    }
  }

  // Aim for as many nights as the budget allows, then pick the best ones
  // while always leaving enough for the cheapest way to fill the rest.
  const free = () => open.filter((game) => !days.has(game.date));
  let target = count - chosen.length;
  while (target > 0) {
    const least = cheapest(free(), target, qty);
    if (least != null && least <= left) break;
    target -= 1;
  }
  for (; target > 0; target -= 1) {
    const pool = free();
    const affordable = pool.filter((game) => {
      const rest = cheapest(pool.filter((other) => other.date !== game.date), target - 1, qty);
      return rest != null && cost(game) + rest <= left;
    });
    const best = affordable.reduce<Game | null>(
      (top, game) => (top == null || fit(game, chosen, spacing) > fit(top, chosen, spacing) ? game : top),
      null,
    );
    if (!best) break;
    take(best);
  }

  chosen.sort((a, b) => a.date.localeCompare(b.date));
  const cheapestAll = cheapest(open, count, qty);
  return {
    picks: chosen.map((game) => ({ game, cost: cost(game), reasons: reasonsFor(game, chosen, open) })),
    total: chosen.reduce((sum, game) => sum + cost(game), 0),
    matching: matching.length,
    cheapestTotal: cheapestAll != null && cheapestAll > options.budget ? cheapestAll : null,
  };
}

export const DEFAULT_PLAN = { days: [] as number[], count: 5, budget: 500 };

export type PlanQuery = {
  teams: string[] | null;
  days: number[];
  count: number;
  budget: number;
  qty: number | null;
  from: string;
  to: string;
  locked: string[];
  skipped: string[];
};

function whole(value: string | null, fallback: number, min: number, max: number): number {
  const n = Number.parseInt(value ?? "", 10);
  return Number.isFinite(n) ? Math.min(max, Math.max(min, n)) : fallback;
}

export function parsePlanQuery(params: URLSearchParams): PlanQuery {
  const date = (key: string) => {
    const value = params.get(key) ?? "";
    return /^\d{4}-\d{2}-\d{2}$/.test(value) ? value : "";
  };
  return {
    teams: params.has("team") ? params.getAll("team").filter(Boolean) : null,
    days: [...new Set(params.getAll("day").map(Number))].filter((d) => Number.isInteger(d) && d >= 0 && d <= 6),
    count: whole(params.get("games"), DEFAULT_PLAN.count, 1, MAX_PLAN_GAMES),
    budget: whole(params.get("budget"), DEFAULT_PLAN.budget, 0, 100_000),
    qty: params.has("qty") ? clampQty(params.get("qty")) : null,
    from: date("from"),
    to: date("to"),
    locked: params.getAll("keep"),
    skipped: params.getAll("skip"),
  };
}

export function planQueryParams(query: PlanQuery & { teams: string[]; qty: number }): URLSearchParams {
  const params = new URLSearchParams();
  // An empty team value keeps "any club" in a shared link.
  for (const team of query.teams.length ? query.teams : [""]) params.append("team", team);
  for (const day of query.days) params.append("day", String(day));
  params.set("games", String(query.count));
  params.set("budget", String(query.budget));
  params.set("qty", String(query.qty));
  if (query.from) params.set("from", query.from);
  if (query.to) params.set("to", query.to);
  for (const id of query.locked) params.append("keep", id);
  for (const id of query.skipped) params.append("skip", id);
  return params;
}
