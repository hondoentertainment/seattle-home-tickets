# Seattle Home Games

A Next.js (App Router) site that lists **published Seattle HOME sporting events** with unofficial mid-tier ticket estimates. Search, filter, sort, save nights, and share the slate. Optional **Sign in with Google** syncs Saved to an account. The site is unofficial, does **not** sell tickets, and has **no live ticket API**.

The GitHub repo and Vercel project stay `seattle-home-tickets`. User-facing name is **Seattle Home Games**.

- **Home (`/`)** — Search + Filters, My teams chips + Home default control, game cards (date, monograms, price for qty, heart Save). First visit can pick teams in one short prompt. Header **Refresh** icon plus Profile. Mobile bottom nav: Home · Teams · Standings · More
- **Plan (`/plan`)** — pick clubs, free days, group size, number of games and a total budget, and get a set of homes that fits. It favors theme nights, holidays and rivalries, mixes clubs, spaces games out, and never goes over budget or books two on one day. Swap any pick, save the set, share the link, or add it to a calendar
- **Calendar (`/api/calendar`)** — a public calendar for clubs (`?team=`) or games (`?id=`). Apple, Outlook and Google can subscribe, so new dates and start times arrive on their own. `&download=1` gives a one-time `.ics`
- **Holidays (`/holidays`)** — holiday showcase, badge key, and holiday-only browsing
- **Teams (`/teams`)** — grouped Pro / College / Other tiles, Edit my teams sheet, plus Pin (college/HS tiles print the sport)
- **Standings (`/standings`)** — published W–L / points tables per Seattle club; upcoming sports are listed without invented records. A table more than 14 days old is labeled an old snapshot
- **Ticket Stats (`/stats`)** — counts and unofficial qty-2 totals for games still to come (not on-field W–L). `/ticket-stats` redirects here
- **Promotions (`/promotions`)** — published theme nights / giveaways from `data/promotions.json` (incomplete calendars marked; nothing invented). Upcoming nights show first; past nights are one tap away
- **Venues (`/venues`)** — neighborhood playbooks (arrive / rain / after) and a Home venue filter
- **Profile (`/profile`)** — identity, My teams pin sheet, Saved, Alerts, default qty stepper / Home default control. Guest prefs work without Google
- **Alerts (`/alerts`)** — in-app prefs only (price chips + toggles; no email or web-push yet)
- **Contact (`/contact`)** — official ticket-office / guest-services pages (this site does not sell tickets)
- **FAQ (`/about`)** — short Q&A. `/faq` redirects here
- **PWA** — installable; offline shell can reopen Home after a first visit

Seeded from official and league schedules researched **as of 6 September 2026**. Prices are estimates, not quotes. Methodology lives on the FAQ, not the calendar.

## What’s on the grid

| Club | Scope in `data/games.json` |
| --- | --- |
| Seattle Mariners | 2026 homes from Sep 6, then every home from the official MLB schedule (81 for 2027), checked daily |
| Seattle Seahawks | Full 2026 regular-season home slate (Weeks 17–18 are road) |
| Seattle Kraken | 2 home preseason + all 41 Climate Pledge regular-season homes through Apr 2027. Finland Global Series omitted |
| Seattle Sounders FC | 2026 homes from Sep 6, then every listed home from the daily feed (7 so far for 2027) |
| Seattle Reign FC | 2026 homes from Sep 6, then every home from the daily feed (15 for 2027) |
| Seattle Storm | 2026 homes from Sep 6, then every home from the daily feed (25 for 2027) |
| UW Football | All 7 published 2026 homes |
| UW Men’s Basketball | Every home from the daily feed, Big Ten included |
| UW Women’s Basketball | Every home from the daily feed, Big Ten included |
| UW Volleyball / M+W Soccer | Remaining 2026 fall homes |
| Seattle U M/W Basketball | Every home from the daily feed, WCC included, plus the Holiday Classic |
| SPU Volleyball + Basketball | Remaining 2026 VB homes and published 2026-27 basketball homes with listed opponents |
| O'Dea / Ballard / Roosevelt / Rainier Beach / Eastside Catholic / Bellevue HS Football | Remaining 2026 published homes only (Metro / KingCo). Sport tagged **HS Football** |
| Touring / exhibit sports | **None upcoming** with a published Seattle-city date after Sep 6, 2026. Exhibition / Touring sport + tag is wired for when dates publish |
| Seattle Torrent (PWHL) | Standings row only — 2026–27 Climate Pledge schedule unpublished |

Away games are excluded. If a conference basketball slate, HS conference week, or touring date was not published yet, it was omitted rather than invented. Big Ten and WCC Seattle home dates published as of Dec 8, 2026 are included.

## My teams, bundles, and group Saved

Home defaults to **My teams** (Mariners, Seahawks, Kraken, Sounders, Reign, Storm, Huskies until you edit). A first-visit **Pick your teams** prompt can change that in one sheet. **Edit teams** (Home, Profile, Teams) groups the catalog by Pro / College / Other, supports select-all / clear for the current group, and reorders pins for Home chips. **All** clears the view without deleting pins. Pins are this-browser only.

**Same-weekend slates** group two or more published homes on the same Fri–Sun window (holiday tags when present). Not a ticket package.

**Copy invite** on Saved adds `invite=1` to the existing `ids=` share link. Recipients can add those games to their Saved. No multi-user RSVP.

## Alerts (in-app)

`/alerts` stores: unofficial price-under-each, published promo nights, outdoor weather risk, tomorrow’s Saved. Matches are listed on that page. **Email and web-push are not sent.** If Google + Redis/Neon are configured, prefs can sync to the account (`/api/alerts`). A future Vercel cron could email those prefs only after a sender (e.g. Resend) is added.

## Prices

Every row has `estPriceEachUsd` (and a stored pair field) for mid-tier seats (not cheapest upper deck, not club). The UI defaults to **2 tickets** and scales displayed prices as `estPriceEachUsd × quantity` (1–19). Cards also show an unofficial typical band (~75–135% of the seed) and the last-checked stamp. Quantity lives in the URL (`qty=`) and `localStorage`. These are **unofficial estimates**, not live marketplace ranges or reserved inventory. Always buy from official club / Ticketmaster / authorized sellers.

The header stats show:

- How many events are visible after filters
- The **sum of estimates for the chosen quantity** if you bought every visible game
- The average estimate per game at that quantity

Mariners prices from 2027 on are carried over from the 2026 estimates by day of the week, and each row says so.

## Ticket links

Each game’s detail panel (click **Tickets** on a card, or the team name on desktop) links out to check live prices:

- Official / primary hubs (mlb.com/mariners, seahawks.com, nhl.com/kraken, soundersfc.com, reignfc.com, storm.wnba.com, gohuskies.com, goseattleu.com, SPU ticket page, O'Dea / Eastside Catholic athletics, Seattle Public Schools digital tickets, plus venue Ticketmaster where useful)
- Marketplaces: Ticketmaster, StubHub, SeatGeek, TickPick, Vivid Seats, and a **Facebook Marketplace** Seattle search (`/marketplace/seattle/search/?query=`)

Marketplace URLs are **search links** for team + opponent + date, not reserved inventory. Facebook Marketplace is peer listings — the user finishes any purchase on Facebook. There is no Marketplace purchase API on this site. No affiliate parameters.

## Weather

Client-side [Open-Meteo](https://open-meteo.com/) forecast for Seattle (47.6062, −122.3321), no API key. About 16 days of daily high/low, precip chance, and wind. Dates beyond that window show **climatology** (“typical for that month in Seattle”), labeled as not a live forecast.

Outdoor venues (T-Mobile Park, Lumen Field, Husky Stadium, Husky Soccer Stadium, West Seattle Stadium, Northwest Athletic Complex, Southeast Athletic Complex, Eastside Catholic, Bellevue HS Stadium) treat weather as a go/wear decision. Indoor venues (Climate Pledge, Alaska Airlines Arena, Redhawk Center, Royal Brougham) still show a travel-day note.

## Travel

Venue profiles live in [`data/venues.json`](data/venues.json): address, neighborhood, transit, parking, rideshare, traffic, plus arrive / rain / after playbook notes. The game sheet is a **trip kit**: tickets, arrival suggestion, weather, transit, neighborhood playbook, share. Typical gameday guidance — not live lot status.

## Saved list and sharing

Tap **Save** on any row (the control reads **Saved** when it is on). That builds a **Saved** list. Open it from **Profile**. The sheet reviews, removes nights, shares the URL, or copies a priced summary. Selection is stored in `localStorage` and in the URL (`ids=`). Share the link so a friend opens the same slate without signing in. **Copy** writes markdown with date, matchup, venue, unofficial quantity estimate, weather blurb, travel one-liner, ticket search links, and a no-sales disclaimer. If the URL gets too long, share falls back to ids-only.

Signed out, Saved stays in this browser. After **Sign in with Google**, the client unions local + server once per login session, writes the union to the account, then treats the server copy as source of truth. Toggles PUT `/api/saved`. If Redis/Neon secrets are missing, Google login can still work and Saved stays on-device.

## Google sign-in (Auth.js)

Auth.js (`next-auth` v5) with the Google provider. The public calendar is not behind a login. Only `/api/saved` requires a session.

Copy [`.env.example`](.env.example) to `.env.local` and paste real values. Do not commit secrets.

| Variable | Required for | Notes |
| --- | --- | --- |
| `AUTH_SECRET` | Real sign-in | `npx auth secret`. Build succeeds with a placeholder if unset |
| `AUTH_GOOGLE_ID` / `AUTH_GOOGLE_SECRET` | Google button | Aliases: `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` |
| `AUTH_URL` | **Production only** | `https://seattle-home-tickets.vercel.app` on the Vercel Production environment. Optional locally (`http://localhost:3000`). **Do not set on Preview** — Auth.js uses `trustHost` and the request host |
| `UPSTASH_REDIS_REST_URL` + `UPSTASH_REDIS_REST_TOKEN` | Account Saved sync | Preferred store |
| `DATABASE_URL` or `POSTGRES_URL` | Account Saved sync | Neon fallback; creates `saved_events` on first write |
| `GH_REFRESH_TOKEN` | Header **Refresh** → Action | Optional. Fine-grained PAT with Actions read/write. Cron still runs without it |

### Google Cloud Console

Create an OAuth **Web application** client. Authorized JavaScript origins:

- `http://localhost:3000`
- `https://seattle-home-tickets.vercel.app`
- any custom domain you add later (this repo does not buy or set DNS)

Authorized redirect URIs:

- `http://localhost:3000/api/auth/callback/google`
- `https://seattle-home-tickets.vercel.app/api/auth/callback/google`
- each Vercel Preview origin you need, `https://<deployment>.vercel.app/api/auth/callback/google` (Google does not allow `*.vercel.app` wildcards)

OAuth consent screen: External, app name **Seattle Home Games**, support email, developer contact. Scopes: email, profile, openid (Auth.js default).

Vercel → Project → Settings → Environment Variables. Add `AUTH_SECRET`, `AUTH_GOOGLE_ID`, and `AUTH_GOOGLE_SECRET` to **Production**. Add `AUTH_URL=https://seattle-home-tickets.vercel.app` to **Production only**. Preview sign-in is optional (add the same Google pair to Preview, leave `AUTH_URL` unset, and register that preview callback in Google Cloud). The calendar still deploys if these are missing.

## Filters

Combine freely (also persisted in the URL):

- Search with autocomplete; arrows highlight a suggestion, **Enter** or **Search** applies it (or the typed query if nothing is highlighted). If the menu is closed, Enter opens it. Escape closes without changing filters. Team / sport / venue hits become filter chips; opponent and tag hits become a text query. Advanced filters stay behind **Filters**; active filters show as dismissible chips with **Clear all**
- Sport, month, venue, and team **dropdowns**: type to narrow, arrows to move, **Enter** or **Add** applies the highlighted option immediately (same as click). Enter on a closed field opens the list. Escape closes without changing the selection
- Ticket quantity is a styled 1–19 listbox (arrows + Enter; Enter opens when closed)
- Category chips (Men / Women / Open — derived from sport: MLB/NFL/NHL/MLS/NCAA men’s / HS football → Men; NWSL/WNBA/NCAA women’s + volleyball / PWHL → Women; Exhibition / Touring → Open); arrows move between chips, Enter applies
- Optional date range
- Saved only (`selected=1` in the URL, or **On calendar** from the Saved sheet)
- Holiday / special browsing lives only on [`/holidays`](/holidays). Home does not have a holiday toggle.

## Holiday / special games

Rows are tagged in data (`specialTags`) for Labor Day weekend, Thanksgiving week, Christmas, New Year’s, MLK Day, Presidents Day, Apple Cup, Homecoming, Seattle Holiday Classic, Decision Day, and selected rivalries. Showcase cards, a badge key, and holiday-only browsing live on **Holidays**. The **Promotions** calendar lists published club/school theme nights and giveaways (bobbleheads, Homecoming, Decision Day, and the like) from [`data/promotions.json`](data/promotions.json). Holiday browsing without a published promo stays on **Holidays**. Matching games still show badges on Home.

## Daily refresh

A GitHub Action (`.github/workflows/daily-refresh.yml`) runs at **7:00 AM America/Los_Angeles**, on `workflow_dispatch` (Actions tab or the header **Refresh** icon), and on `repository_dispatch` type `catalog-refresh`. Vercel Cron is not used: only a git commit can update the last-checked stamp and trigger a production redeploy.

GitHub cron is UTC-only, so the workflow fires at `0 14 * * *` (7:00 PDT) and `0 15 * * *` (7:00 PST). A gate step checks `TZ=America/Los_Angeles` and **no-ops unless the local hour is 07 or 08** (08 covers a late cron tick). Manual / header-icon runs skip that gate.

What it **does**:

- Checks out `main` (not the triggering branch)
- Regenerates `data/games.json` from `scripts/generate-games.py` (published-date seed)
- Reads league feeds with `scripts/sync-feeds.py` into `data/feeds/`, then merges them into the catalog and standings. Those are the MLB Stats API (Mariners), the NHL schedule and standings (Kraken), and ESPN's public schedule and standings JSON (Seahawks, Storm, Sounders, Reign, UW football and basketball, Seattle U basketball). ESPN and the NHL do not document these addresses, so they can change without notice. A feed that fails, returns a partial schedule, loses more than half its upcoming games, or returns a record that does not add up, keeps its last good file
- Runs `scripts/refresh-prices.py` (stub — live marketplace scrapes are not implemented)
- Writes `data/refresh.json` (`lastChecked`, `catalogAsOf`, whether the seed matched)
- Validates the stamp (`npm run validate-refresh`)
- Lints, tests and builds
- If the catalog drifted from the seed: opens a PR (`chore/catalog-seed-drift`) for review
- If the seed matched: commits the stamp and any league feed changes to `main`, after lint, tests and the build pass (rebase/retry on race; stamp PR if push is blocked) so Vercel redeploys and Home / footer update
- Writes a job summary so each run is visible in the Actions log

What it **does not**:

- Scrape official or secondary ticket sites for live prices
- Invent unpublished conference basketball dates, scores, or standings
- Bump `games.json` `asOf` just because the clock moved
- Pull standings for clubs without a feed, or invent promo calendars (edit [`data/standings.json`](data/standings.json) when those tables move; edit [`data/promotions.json`](data/promotions.json) when clubs publish new nights)

### Header Refresh icon

The site header has an icon-only **Refresh** control (circular arrows, 44px tap target, `aria-label="Refresh"`) next to Profile on mobile and desktop. It:

1. Reloads this page (`router.refresh()`) and refetches the Open-Meteo travel forecast
2. Calls `POST /api/refresh`, which does **not** invent a new catalog
3. If `GH_REFRESH_TOKEN` is set on Vercel, queues the GitHub Action (`workflow_dispatch`, reason `home-refresh-button`)
4. Shows a toast with an honest result (queued / already running / recent / not configured / failed) plus last-checked time

Without the token, Refresh still works: it reloads cached page data and tells you the last-checked stamp. It will not say the catalog was rebuilt. Filters, Saved, and Google auth are untouched.

Optional Production secret:

| Variable | Required for | Notes |
| --- | --- | --- |
| `GH_REFRESH_TOKEN` | Header icon → Action | Fine-grained PAT with **Actions: Read and write** on this repo. Classic: `public_repo` + `workflow` (or `repo` if private). Not needed for the 7am cron. |

The site shows **catalog as of** + last checked in the footer. If the seed and `data/games.json` differ, the stamp says **seed review pending**. Prices remain unofficial mid-tier estimates.

## Local development

```bash
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

```bash
npm run build
npm start
```

`npm run lint` runs ESLint, `npm run typecheck` runs TypeScript, and `npm test` runs the unit tests in `tests/` (dates, filters, share links, saved lists, and the published data files). CI runs all of them plus a build on every pull request. `npm run validate-refresh` checks `data/refresh.json` against `data/games.json` (same check the daily Action runs). `python3 -m unittest discover -s scripts/tests` checks the league feed reader without a network.

Data lives in [`data/games.json`](data/games.json). Published promotions live in [`data/promotions.json`](data/promotions.json). Types are in [`lib/types.ts`](lib/types.ts). To regenerate the game catalog after editing [`scripts/generate-games.py`](scripts/generate-games.py):

```bash
python3 scripts/generate-games.py
```

Standings live in [`data/standings.json`](data/standings.json) — the same seed style as the game catalog. Each row cites a published table and an `asOf` date. Refresh by editing that file when league tables move; the daily GitHub Action only updates clubs that have an official feed in `data/feeds/`, whose row replaces the older hand-entered one.

## Stack

- Next.js 16 App Router, TypeScript, Tailwind CSS v4
- Client-side [TanStack Table](https://tanstack.com/table) v9 for column sort
- Auth.js v5 (Google) + optional Upstash Redis or Neon for Saved
- `@vercel/analytics` (privacy-friendly page views; no custom domain required)
- Web app manifest + service worker for an installable shell (offline Home after first visit; no push)
- Published JSON for the catalog, updated daily from official league feeds where one exists (no live score or ticket APIs)

## Deploy on Vercel

This is a standard Next.js app. No `vercel.json` is required. Preview deploys are not gated on auth secrets.

1. Push the repo to GitHub.
2. In Vercel: **Add New Project** → import the repo.
3. Framework preset: Next.js. Build command: `npm run build`. Output: default.
4. Add env vars from the table above when you are ready for Google sign-in / Saved sync.
5. Deploy. Subsequent pushes to `main` rebuild automatically if the project is git-linked.

**GitHub Actions permissions (required for the 7am stamp commit):** Repo → Settings → Actions → General → Workflow permissions → **Read and write**. Enable **Allow GitHub Actions to create and approve pull requests** so a seed-drift or blocked-push stamp PR can open. The header Refresh token (`GH_REFRESH_TOKEN`) is separate and only needed to queue that workflow from production.

**Custom domain (optional, not done in this repo):** in Vercel → Project → Settings → Domains, add the hostname you control, then create the DNS records Vercel shows (usually `A` / `CNAME`). Add that origin and `/api/auth/callback/google` in Google Cloud. Do not buy a domain from this codebase.

Or with the Vercel CLI:

```bash
npx vercel
```

## Data sources (early Sep 2026)

- MLB.com, CBS Sports, Baseball-Reference — Mariners 2026
- Seahawks.com 2026 schedule release; ESPN NFL
- NHL.com/Kraken schedule + preseason releases; 2026–27 season listings
- SoundersFC / MLS / Ticketmaster home listings
- ReignFC.com single-match tickets
- Storm.wnba.com 2026 schedule
- MLB.com Mariners standings (66–77, 3rd AL West as of Sep 6, 2026)
- NFL.com 2026 NFC West standings (0–0–0 before Week 1)
- ESPN MLS / NWSL club tables (Sounders 7–6–9, 13th West; Reign 9–4–8, 9th)
- WNBA.com standings (Storm 8–32, 15th)
- GoHuskies.com / FOX Big Ten football (Huskies 0–0, AP 17 entering Apple Cup)
- GoHuskies.com football, basketball, volleyball, soccer
- GoSeattleU.com 2026-27 basketball schedules
- SPUFalcons.com 2026 volleyball and 2026-27 basketball schedules
- O’Dea.org / Ballard HS athletics / EastsideCatholic.org 2026 football schedules
- MaxPreps (WIAA partner) Roosevelt and Bellevue 2026-27 football glances
- Seattle Public Schools digital athletic tickets
- PWHL Seattle Torrent FAQ (2026–27 schedule unpublished as of Sep 6)

Kickoff times marked `TBD` were not published yet (common for Big Ten football flex windows and most college basketball tips).
