import type { Game } from "@/lib/types";

const PACIFIC = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/Los_Angeles",
  hourCycle: "h23",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
});

/** "7:10 PM" as minutes after midnight, or null while the time is TBD. */
export function clockMinutes(timePt: string): number | null {
  const match = timePt.trim().match(/^(\d{1,2}):(\d{2})\s*(AM|PM)\b/i);
  if (!match) return null;
  const hour = (Number(match[1]) % 12) + (match[3].toUpperCase() === "PM" ? 12 : 0);
  return hour * 60 + Number(match[2]);
}

function pacificOffsetMinutes(at: number): number {
  const parts = Object.fromEntries(
    PACIFIC.formatToParts(new Date(at)).map((part) => [part.type, Number(part.value)]),
  );
  const wall = Date.UTC(parts.year, parts.month - 1, parts.day, parts.hour, parts.minute);
  return Math.round((wall - at) / 60_000);
}

/** The published Pacific start as a real instant, or null while the time is TBD. */
export function gameStart(game: Pick<Game, "date" | "timePt">): Date | null {
  const minutes = clockMinutes(game.timePt);
  if (minutes == null) return null;
  const wall = Date.parse(`${game.date}T00:00:00Z`) + minutes * 60_000;
  return new Date(wall - pacificOffsetMinutes(wall - pacificOffsetMinutes(wall) * 60_000) * 60_000);
}
