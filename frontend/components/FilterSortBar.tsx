"use client";

import React from "react";
import { ALL_STORES } from "@/lib/mock-products";
import { SortOption, StoreName } from "@/types/product";

interface FilterSortBarProps {
  selectedStores: StoreName[];
  onToggleStore: (store: StoreName) => void;
  onSelectAllStores: () => void;
  sortBy: SortOption;
  onSortChange: (sort: SortOption) => void;
  totalResults: number;
  lowestPrice: number | null;
}

export function FilterSortBar({
  selectedStores,
  onToggleStore,
  onSelectAllStores,
  sortBy,
  onSortChange,
  totalResults,
  lowestPrice,
}: FilterSortBarProps) {
  const allSelected = selectedStores.length === ALL_STORES.length;

  return (
    <div className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs sm:flex-row sm:items-center sm:justify-between">
      <div className="flex flex-wrap items-center gap-2">
        <span className="mr-1 text-xs font-semibold uppercase tracking-wider text-slate-500">
          Stores:
        </span>
        <button
          type="button"
          onClick={onSelectAllStores}
          className={`rounded-full px-3 py-1.5 text-xs font-medium transition ${
            allSelected
              ? "bg-slate-900 text-white"
              : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
          }`}
        >
          All
        </button>

        {ALL_STORES.map((store) => {
          const active = selectedStores.includes(store);
          return (
            <button
              key={store}
              type="button"
              onClick={() => onToggleStore(store)}
              className={`rounded-full px-3 py-1.5 text-xs font-medium transition ${
                active
                  ? "bg-indigo-600 text-white shadow-xs"
                  : "border border-slate-200 bg-white text-slate-600 hover:border-slate-300 hover:bg-slate-50"
              }`}
            >
              {store}
            </button>
          );
        })}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-4 sm:justify-end">
        <div className="text-xs text-slate-600">
          <span className="font-semibold text-slate-900">{totalResults}</span>{" "}
          {totalResults === 1 ? "result" : "results"}
          {lowestPrice !== null && (
            <>
              {" · "}
              Best:{" "}
              <span className="font-semibold text-emerald-600">
                ${lowestPrice.toFixed(2)}
              </span>
            </>
          )}
        </div>

        <div className="flex items-center gap-2">
          <label
            htmlFor="sort-select"
            className="text-xs font-medium text-slate-500"
          >
            Sort:
          </label>
          <select
            id="sort-select"
            value={sortBy}
            onChange={(e) => onSortChange(e.target.value as SortOption)}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-800 focus:border-indigo-500 focus:outline-none"
          >
            <option value="relevance">Fastest First (Arrival Order)</option>
            <option value="price_asc">Price: Low to High</option>
            <option value="price_desc">Price: High to Low</option>
            <option value="rating_desc">Highest Rated</option>
          </select>
        </div>
      </div>
    </div>
  );
}
