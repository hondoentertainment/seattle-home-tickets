"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { CalendarLinks } from "@/components/calendar-links";
import { FilterCombobox } from "@/components/filter-combobox";
import { GameDetail } from "@/components/game-detail";
import { QuantityStepper } from "@/components/quantity-picker";
import { TeamMark } from "@/components/team-mark";
import { catalog, upcomingGames } from "@/lib/catalog";
import { toast } from "@/lib/feedback";
import { FIELD_INPUT } from "@/lib/field-control";
import { formatGameDateShort, formatSpecialTag, formatUsd } from "@/lib/format";
import {
  MAX_PLAN_GAMES,
  buildPlan,
  parsePlanQuery,
  planQueryParams,
  type PlanQuery,
} from "@/lib/planner";
import { qtyEstimateLabel } from "@/lib/quantity";
import { unionSavedIds } from "@/lib/saved-ids";
import { useStoredShortlist } from "@/lib/shortlist";
import { displayMark } from "@/lib/teams";
import type { WeatherBlurb } from "@/lib/types";
import { usePinnedTeams } from "@/lib/use-my-teams";
import { requestShortlistOpen, writeStoredIds } from "@/lib/url-state";
import { getForecast, weatherForDate } from "@/lib/weather";

/** Seattle's forecast for the open game, loaded the first time one opens. */
function useGameWeather(date: string | undefined): WeatherBlurb | undefined {
  const [forecast, setForecast] = useState<Awaited<ReturnType<typeof getForecast>> | undefined>();
  const wanted = date != null;
  useEffect(() => {
    if (!wanted) return;
    let cancelled = false;
    getForecast().then((next) => {
      if (!cancelled) setForecast(next);
    });
    return () => {
      cancelled = true;
    };
  }, [wanted]);
  return date && forecast !== undefined ? weatherForDate(date, forecast) : undefined;
}

const DAY_LABELS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const DAY_ORDER = [1, 2, 3, 4, 5, 6, 0];
const LABEL = "mb-2 block text-xs font-semibold uppercase tracking-wider text-muted";
const PILL =
  "inline-flex min-h-11 items-center rounded-full border border-card-border px-3 text-xs font-semibold text-foreground hover:border-accent/50";

export function SeasonPlanner() {
  const params = useSearchParams();
  const [query, setQuery] = useState<PlanQuery>(() => parsePlanQuery(new URLSearchParams(params)));
  const pinned = usePinnedTeams();
  const { ids: savedIds, qty: storedQty } = useStoredShortlist();
  const [openId, setOpenId] = useState<string | null>(null);

  const teamOptions = useMemo(
    () => [...new Set(upcomingGames().map((game) => game.team))].sort(),
    [],
  );
  const teams = useMemo(
    () => (query.teams ?? pinned).filter((team) => teamOptions.includes(team)),
    [query.teams, pinned, teamOptions],
  );
  const qty = query.qty ?? storedQty;
  const plan = useMemo(
    () =>
      buildPlan(
        catalog.games,
        { teams, days: query.days, count: query.count, budget: query.budget, qty, from: query.from, to: query.to },
        query,
      ),
    [teams, query, qty],
  );
  const pickIds = plan.picks.map((pick) => pick.game.id);
  const allSaved = pickIds.length > 0 && pickIds.every((id) => savedIds.includes(id));
  const openGame = catalog.games.find((game) => game.id === openId);

  const weather = useGameWeather(openGame?.date);

  /** A new question drops earlier swaps. Swaps pass their own lists. */
  function change(next: Partial<PlanQuery>) {
    const merged = { ...query, locked: [], skipped: [], ...next };
    setQuery(merged);
    const url = planQueryParams({ ...merged, teams: merged.teams ?? teams, qty: merged.qty ?? qty });
    window.history.replaceState(null, "", `?${url}`);
  }

  function swap(id: string) {
    const locked = pickIds.filter((item) => item !== id);
    const skipped = [...query.skipped, id];
    const next = buildPlan(
      catalog.games,
      { teams, days: query.days, count: query.count, budget: query.budget, qty, from: query.from, to: query.to },
      { locked, skipped },
    );
    if (next.picks.length < plan.picks.length) {
      toast("No other game fits. Raise the budget or add days.");
      return;
    }
    change({ locked, skipped });
  }

  function toggleTeam(team: string) {
    change({ teams: teams.includes(team) ? teams.filter((item) => item !== team) : [...teams, team] });
  }

  async function copyLink() {
    const url = planQueryParams({ ...query, teams, qty });
    try {
      await navigator.clipboard.writeText(`${window.location.origin}/plan?${url}`);
      toast("Plan link copied");
    } catch {
      toast("Couldn't copy. Use the address bar instead.");
    }
  }

  return (
    <div className="mt-6 grid gap-6 lg:grid-cols-[22rem_minmax(0,1fr)]">
      <form
        className="space-y-5 self-start rounded-2xl border border-card-border bg-card/80 p-4"
        onSubmit={(event) => event.preventDefault()}
        aria-label="Plan settings"
      >
        <div>
          <FilterCombobox label="Clubs" options={teamOptions} selected={teams} onToggle={toggleTeam} />
          {teams.length ? null : <p className="mt-2 text-xs text-muted">None picked, so any club counts.</p>}
        </div>

        <div role="group" aria-label="Free days">
          <span className={LABEL}>Free days</span>
          <div className="grid grid-cols-7 gap-1">
            {DAY_ORDER.map((day) => {
              const on = query.days.includes(day);
              return (
                <button
                  key={day}
                  type="button"
                  aria-pressed={on}
                  onClick={() =>
                    change({ days: on ? query.days.filter((d) => d !== day) : [...query.days, day].sort() })
                  }
                  className={`min-h-11 rounded-xl border text-xs font-semibold ${
                    on
                      ? "border-accent bg-accent/20 text-foreground"
                      : "border-card-border bg-background text-muted hover:text-foreground"
                  }`}
                >
                  {DAY_LABELS[day]}
                </button>
              );
            })}
          </div>
          <p className="mt-1.5 text-xs text-muted">
            {query.days.length ? "Only games on these days." : "None picked, so any day counts."}
          </p>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <label>
            <span className={LABEL}>Games</span>
            <input
              type="number"
              inputMode="numeric"
              min={1}
              max={MAX_PLAN_GAMES}
              value={query.count || ""}
              onChange={(event) =>
                change({ count: Math.min(MAX_PLAN_GAMES, Math.max(0, Number(event.target.value) || 0)) })
              }
              className={FIELD_INPUT}
            />
          </label>
          <label>
            <span className={LABEL}>Total budget ($)</span>
            <input
              type="number"
              inputMode="numeric"
              min={0}
              step={50}
              value={query.budget || ""}
              onChange={(event) =>
                change({ budget: Math.min(100_000, Math.max(0, Math.round(Number(event.target.value)) || 0)) })
              }
              className={FIELD_INPUT}
            />
          </label>
          <label>
            <span className={LABEL}>From</span>
            <input
              type="date"
              value={query.from}
              onChange={(event) => change({ from: event.target.value })}
              className={FIELD_INPUT}
            />
          </label>
          <label>
            <span className={LABEL}>To</span>
            <input
              type="date"
              value={query.to}
              onChange={(event) => change({ to: event.target.value })}
              className={FIELD_INPUT}
            />
          </label>
        </div>

        <div>
          <span className={LABEL}>Group size</span>
          <QuantityStepper value={qty} onChange={(next) => change({ qty: next })} />
        </div>
      </form>

      <section aria-label="Your plan" className="min-w-0 space-y-4">
        <div role="status" className="rounded-2xl border border-card-border bg-card/80 p-4">
          <p className="text-2xl font-semibold tabular-nums text-foreground">
            {plan.picks.length} {plan.picks.length === 1 ? "game" : "games"} · {formatUsd(plan.total)}
          </p>
          <p className="mt-1 text-sm text-muted">
            {plan.picks.length
              ? `${formatUsd(query.budget - plan.total)} left of ${formatUsd(query.budget)} ${qtyEstimateLabel(qty)}.`
              : null}{" "}
            <Shortfall plan={plan} count={query.count} />
          </p>
        </div>

        {plan.picks.length ? (
          <>
            <ol className="space-y-3">
              {plan.picks.map(({ game, cost, reasons }) => (
                <li
                  key={game.id}
                  className="flex flex-wrap items-center gap-3 rounded-2xl border border-card-border bg-card/80 p-3 sm:flex-nowrap"
                >
                  <TeamMark mark={displayMark(game.team, game.sport)} size="card" />
                  <div className="min-w-0 flex-1">
                    <p className="text-xs font-semibold text-accent">
                      {formatGameDateShort(game.date)} · {game.timePt}
                    </p>
                    <h2 className="text-sm font-semibold text-foreground">
                      {displayMark(game.team, game.sport).short} vs {game.opponent}
                    </h2>
                    <p className="text-xs text-muted">{game.venue}</p>
                    <p className="mt-1 text-xs text-gold">{reasons.map(formatSpecialTag).join(" · ")}</p>
                  </div>
                  <div className="flex w-full items-center justify-end gap-2 sm:w-auto">
                    <span className="mr-auto text-sm font-semibold tabular-nums text-foreground sm:mr-1">
                      {formatUsd(cost)}
                    </span>
                    <button
                      type="button"
                      onClick={() => swap(game.id)}
                      aria-label={`Swap ${game.team} vs ${game.opponent} for another game`}
                      className={PILL}
                    >
                      Swap
                    </button>
                    <button
                      type="button"
                      onClick={() => setOpenId(game.id)}
                      aria-label={`Details for ${game.team} vs ${game.opponent}`}
                      className={PILL}
                    >
                      Details
                    </button>
                  </div>
                </li>
              ))}
            </ol>

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => {
                  if (allSaved) {
                    requestShortlistOpen();
                    return;
                  }
                  writeStoredIds(unionSavedIds(savedIds, pickIds));
                  toast("Plan added to Saved");
                }}
                className="inline-flex min-h-11 items-center rounded-full bg-accent px-4 text-sm font-semibold text-background"
              >
                {allSaved ? "Open Saved" : "Save these games"}
              </button>
              <button type="button" onClick={copyLink} className={PILL}>
                Copy plan link
              </button>
            </div>
            <div className="rounded-2xl border border-card-border bg-card/80 p-4">
              <h2 className="mb-2 text-sm font-semibold text-foreground">Put this plan on a calendar</h2>
              <CalendarLinks pick={{ ids: pickIds }} />
            </div>
          </>
        ) : null}
        <p className="text-xs leading-5 text-muted">
          The planner looks for theme nights, holidays and rivalries, mixes clubs, spaces games out and
          never books two on one day. It can&apos;t see real prices or seats, so check both before you
          buy. To browse everything, go <Link href="/" className="text-accent hover:underline">Home</Link>.
        </p>
      </section>

      {openGame ? (
        <GameDetail
          game={openGame}
          weather={weather}
          qty={qty}
          saved={savedIds.includes(openGame.id)}
          onToggleSave={() =>
            writeStoredIds(
              savedIds.includes(openGame.id)
                ? savedIds.filter((id) => id !== openGame.id)
                : [...savedIds, openGame.id],
            )
          }
          onClose={() => setOpenId(null)}
        />
      ) : null}
    </div>
  );
}

function Shortfall({ plan, count }: { plan: ReturnType<typeof buildPlan>; count: number }) {
  if (plan.picks.length >= count) return null;
  if (!plan.matching) return <>No games match. Add a club, a day or a longer date range.</>;
  if (plan.cheapestTotal != null) {
    return <>{count} games would cost at least {formatUsd(plan.cheapestTotal)}.</>;
  }
  return <>That is every night that fits. Add a club, a day or a longer date range for more.</>;
}
