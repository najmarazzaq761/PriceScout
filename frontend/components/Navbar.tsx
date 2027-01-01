import React from "react";
import { ALL_STORES } from "@/lib/mock-products";
import { PlanId } from "@/components/PricingModal";

interface NavbarProps {
  dataSource?: "live" | "mock";
  currentPlan?: PlanId;
  onOpenPricing?: () => void;
}

export function Navbar({
  dataSource,
  currentPlan = "free",
  onOpenPricing,
}: NavbarProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/85 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3.5 sm:px-6 lg:px-8">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
            <svg
              className="h-5 w-5"
              fill="none"
              viewBox="0 0 24 24"
              strokeWidth={2}
              stroke="currentColor"
              aria-hidden="true"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M21 21l-5.197-5.197m0 0A7.5 7.5 0 105.196 5.196a7.5 7.5 0 0010.607 10.607z"
              />
            </svg>
          </div>
          <div>
            <span className="text-lg font-bold tracking-tight text-slate-900">
              Price<span className="text-indigo-600">Scout</span>
            </span>
            <p className="hidden text-xs text-slate-500 sm:block">
              Real-time multi-store price comparison
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className="hidden items-center gap-1.5 md:flex">
            {ALL_STORES.map((store) => (
              <span
                key={store}
                className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs font-medium text-slate-600"
              >
                {store}
              </span>
            ))}
          </div>

          {dataSource && (
            <span
              title={
                dataSource === "live"
                  ? "Connected to FastAPI backend"
                  : "Using preview mock data until FastAPI backend is running"
              }
              className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ${
                dataSource === "live"
                  ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-600/20"
                  : "bg-amber-50 text-amber-700 ring-1 ring-amber-600/20"
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  dataSource === "live" ? "bg-emerald-500" : "bg-amber-500"
                }`}
              />
              {dataSource === "live" ? "Live API" : "Preview Mode"}
            </span>
          )}

          {onOpenPricing && (
            <button
              type="button"
              onClick={onOpenPricing}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-xs transition hover:bg-indigo-700"
            >
              {currentPlan === "free"
                ? "Upgrade / Pay"
                : `${currentPlan.toUpperCase()} Plan`}
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
