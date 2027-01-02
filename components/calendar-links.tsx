"use client";

import { useSyncExternalStore } from "react";
import { calendarPath, googleCalendarUrl, webcalUrl, type CalendarPick } from "@/lib/calendar";

const PILL =
  "inline-flex min-h-11 items-center rounded-full border border-card-border px-3 text-xs font-semibold text-foreground hover:border-accent/50";

const subscribe = () => () => {};

/** Subscribe (stays up to date) or download (a one-time copy). */
export function CalendarLinks({ pick, note }: { pick: CalendarPick; note?: string }) {
  const origin = useSyncExternalStore(subscribe, () => window.location.origin, () => "");
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-2">
        <a href={origin ? webcalUrl(origin, pick) : calendarPath(pick)} className={PILL}>
          Apple or Outlook
        </a>
        <a
          href={origin ? googleCalendarUrl(origin, pick) : calendarPath(pick)}
          target="_blank"
          rel="noopener noreferrer"
          className={PILL}
        >
          Google Calendar
        </a>
        <a href={calendarPath(pick, true)} download className={PILL}>
          Download .ics
        </a>
      </div>
      <p className="text-xs leading-5 text-muted">
        {note ??
          "Apple, Outlook and Google keep checking for new dates and start times. The download is a one-time copy."}
      </p>
    </div>
  );
}
