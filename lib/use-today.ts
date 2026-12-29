"use client";

import { useSyncExternalStore } from "react";
import { pacificTodayIso } from "@/lib/format";

function subscribe(onChange: () => void) {
  const timer = window.setInterval(onChange, 60_000);
  return () => window.clearInterval(timer);
}

/**
 * Today in Seattle. Rolls over at midnight in a tab that stays open.
 * `renderedDay` is the day the server rendered with, so hydration matches the HTML.
 */
export function useToday(renderedDay: string): string {
  return useSyncExternalStore(
    subscribe,
    () => pacificTodayIso(),
    () => renderedDay,
  );
}
