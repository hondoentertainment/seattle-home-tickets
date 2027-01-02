import mlb from "@/data/feeds/mlb.json";
import type { StandingRow } from "@/lib/standings";

/** One file per league, written by scripts/sync-feeds.py. */
export type LeagueFeed = {
  source: string;
  sourceUrl: string;
  team: string;
  sport: string;
  season: string;
  asOf: string;
  standings: StandingRow[];
};

export const feeds = [mlb] as unknown as LeagueFeed[];
