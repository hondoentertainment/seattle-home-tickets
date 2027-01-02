import { gamesCalendar } from "@/lib/calendar";
import { PRODUCT_NAME } from "@/lib/brand";
import { catalog } from "@/lib/catalog";
import { refreshStamp } from "@/lib/refresh";

/**
 * Public calendar of published games: ?team=…&team=… or ?id=…&id=….
 * Calendar apps re-read it on their own, so new dates and times reach them.
 */
export function GET(request: Request) {
  const url = new URL(request.url);
  const teams = new Set(url.searchParams.getAll("team"));
  const ids = new Set(url.searchParams.getAll("id"));
  if (!teams.size && !ids.size) {
    return Response.json({ error: "Name at least one team or game." }, { status: 400 });
  }
  const games = catalog.games.filter((game) => teams.has(game.team) || ids.has(game.id));
  const known = catalog.games.find((game) => teams.has(game.team))?.team;
  const name = teams.size === 1 && !ids.size && known ? `${known} home games` : PRODUCT_NAME;
  const body = gamesCalendar(games, {
    name,
    origin: url.origin,
    checked: new Date(refreshStamp.lastChecked),
  });
  const disposition = url.searchParams.get("download") === "1" ? "attachment" : "inline";
  return new Response(body, {
    headers: {
      "Content-Type": "text/calendar; charset=utf-8",
      "Content-Disposition": `${disposition}; filename="seattle-home-games.ics"`,
      "Cache-Control": "public, max-age=0, s-maxage=3600",
    },
  });
}
