import type { Metadata } from "next";
import { Suspense } from "react";
import { SeasonPlanner } from "@/components/season-planner";
import { pageTitle } from "@/lib/brand";

export const metadata: Metadata = {
  title: pageTitle("Plan my season"),
  description:
    "Pick your clubs, free days, group size and budget, and get a set of Seattle home games that fits.",
};

export default function PlanPage() {
  return (
    <div className="page-gutter mx-auto w-full max-w-7xl flex-1 py-8">
      <h1 className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
        Plan my season
      </h1>
      <p className="mt-2 max-w-2xl text-sm leading-6 text-muted">
        Say who you follow, when you are free and what you want to spend. You get a set of home games
        that fits, spread across clubs and weeks. Prices are unofficial estimates.
      </p>
      <Suspense fallback={<p className="mt-6 text-sm text-muted">Loading the planner…</p>}>
        <SeasonPlanner />
      </Suspense>
    </div>
  );
}
