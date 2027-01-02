import mlb from "@/data/feeds/mlb.json";
import nhl from "@/data/feeds/nhl.json";
import reign from "@/data/feeds/reign.json";
import seahawks from "@/data/feeds/seahawks.json";
import sounders from "@/data/feeds/sounders.json";
import storm from "@/data/feeds/storm.json";
import suMbb from "@/data/feeds/su-mbb.json";
import suWbb from "@/data/feeds/su-wbb.json";
import uwFootball from "@/data/feeds/uw-football.json";
import uwMbb from "@/data/feeds/uw-mbb.json";
import uwWbb from "@/data/feeds/uw-wbb.json";
import type { StandingRow } from "@/lib/standings";

/** One file per club and sport, written by scripts/sync-feeds.py. */
export type LeagueFeed = {
  source: string;
  sourceUrl: string;
  team: string;
  sport: string;
  season: string;
  asOf: string;
  standings: StandingRow[];
};

export const feeds = [
  mlb,
  seahawks,
  nhl,
  sounders,
  reign,
  storm,
  uwFootball,
  uwMbb,
  uwWbb,
  suMbb,
  suWbb,
] as unknown as LeagueFeed[];
