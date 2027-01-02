import { venueFor } from "@/lib/catalog";
import { PRODUCT_NAME } from "@/lib/brand";
import { formatUsd } from "@/lib/format";
import { gameStart } from "@/lib/game-time";
import { sportTileLabel } from "@/lib/teams";
import { ticketLinks } from "@/lib/tickets";
import type { Game } from "@/lib/types";

/** Typical length, only used to block time on a calendar. */
function durationMinutes(sport: string): number {
  if (sport === "NFL" || sport === "NCAA Football") return 210;
  if (/Soccer|MLS|NWSL|Basketball|WNBA|Volleyball/.test(sport)) return 120;
  if (sport === "HS Football") return 150;
  return 180;
}

function escapeText(value: string): string {
  return value.replace(/\\/g, "\\\\").replace(/[,;]/g, "\\$&").replace(/\r?\n/g, "\\n");
}

/** RFC 5545 lines hold at most 75 octets. Longer ones continue after a space. */
export function foldLine(line: string): string {
  const encoder = new TextEncoder();
  const out: string[] = [];
  let current = "";
  let size = 0;
  for (const char of line) {
    const bytes = encoder.encode(char).length;
    if (size + bytes > 75) {
      out.push(current);
      current = " ";
      size = 1;
    }
    current += char;
    size += bytes;
  }
  return [...out, current].join("\r\n");
}

function stamp(date: Date): string {
  return date.toISOString().replace(/[-:]|\.\d{3}/g, "");
}

function nextDay(iso: string): string {
  const date = new Date(`${iso}T12:00:00Z`);
  date.setUTCDate(date.getUTCDate() + 1);
  return date.toISOString().slice(0, 10).replaceAll("-", "");
}

function gameEvent(game: Game, origin: string, checked: Date): string[] {
  const venue = venueFor(game.venue);
  const start = gameStart(game);
  const label = sportTileLabel(game.sport);
  const official = ticketLinks(game, venue)[0];
  const times = start
    ? [
        `DTSTART:${stamp(start)}`,
        `DTEND:${stamp(new Date(start.getTime() + durationMinutes(game.sport) * 60_000))}`,
      ]
    : [
        `DTSTART;VALUE=DATE:${game.date.replaceAll("-", "")}`,
        `DTEND;VALUE=DATE:${nextDay(game.date)}`,
      ];
  const description = [
    start ? null : "Start time not published yet. This updates when it is.",
    game.specialTags.length ? game.specialTags.join(", ") : null,
    `About ${formatUsd(game.estPriceEachUsd)} a seat (unofficial estimate, not a quote).`,
    official ? `Tickets: ${official.href}` : null,
    venue ? `Transit: ${venue.transit}` : null,
  ].filter(Boolean);
  return [
    "BEGIN:VEVENT",
    `UID:${game.id}@seattle-home-games`,
    `DTSTAMP:${stamp(checked)}`,
    ...times,
    `SUMMARY:${escapeText(`${game.team} vs ${game.opponent} (${label})`)}`,
    `LOCATION:${escapeText(venue ? `${game.venue}, ${venue.address}` : game.venue)}`,
    `DESCRIPTION:${escapeText(description.join("\n"))}`,
    `URL:${origin}/?ids=${encodeURIComponent(game.id)}&selected=1`,
    start ? "TRANSP:OPAQUE" : "TRANSP:TRANSPARENT",
    "END:VEVENT",
  ];
}

export function gamesCalendar(
  games: readonly Game[],
  { name, origin, checked }: { name: string; origin: string; checked: Date },
): string {
  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    `PRODID:-//${PRODUCT_NAME}//EN`,
    "CALSCALE:GREGORIAN",
    "METHOD:PUBLISH",
    `NAME:${escapeText(name)}`,
    `X-WR-CALNAME:${escapeText(name)}`,
    "X-WR-TIMEZONE:America/Los_Angeles",
    "REFRESH-INTERVAL;VALUE=DURATION:PT12H",
    "X-PUBLISHED-TTL:PT12H",
    ...games.flatMap((game) => gameEvent(game, origin, checked)),
    "END:VCALENDAR",
  ];
  return `${lines.map(foldLine).join("\r\n")}\r\n`;
}

export type CalendarPick = { teams?: readonly string[]; ids?: readonly string[] };

export function calendarPath({ teams = [], ids = [] }: CalendarPick, download = false): string {
  const params = new URLSearchParams();
  for (const team of teams) params.append("team", team);
  for (const id of ids) params.append("id", id);
  if (download) params.set("download", "1");
  return `/api/calendar?${params}`;
}

/** webcal: opens the subscribe dialog in Apple Calendar and Outlook. */
export function webcalUrl(origin: string, pick: CalendarPick): string {
  return `${origin.replace(/^https?:/, "webcal:")}${calendarPath(pick)}`;
}

export function googleCalendarUrl(origin: string, pick: CalendarPick): string {
  return `https://calendar.google.com/calendar/r?cid=${encodeURIComponent(webcalUrl(origin, pick))}`;
}
