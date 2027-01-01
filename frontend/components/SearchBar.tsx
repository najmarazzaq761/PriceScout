"use client";

import React, { FormEvent, useState } from "react";
import { SearchProvider } from "@/types/product";

interface SearchBarProps {
  initialQuery: string;
  onSearch: (query: string, provider?: SearchProvider) => void;
  isLoading: boolean;
  activeProvider: SearchProvider;
}

const POPULAR_SEARCHES = [
  "Samsung S25",
  "Sony WH-1000XM5",
  "MacBook Air M3",
  "Nintendo Switch OLED",
];

export function SearchBar({
  initialQuery,
  onSearch,
  isLoading,
  activeProvider,
}: SearchBarProps) {
  const [input, setInput] = useState(initialQuery);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (trimmed) {
      onSearch(trimmed, "brightdata");
    }
  };

  const handleSerpClick = () => {
    const trimmed = input.trim();
    if (trimmed) {
      onSearch(trimmed, "serp");
    }
  };

  return (
    <div className="w-full">
      <form onSubmit={handleSubmit} className="relative mx-auto max-w-3xl">
        <div className="flex items-center overflow-hidden rounded-2xl border border-slate-300 bg-white shadow-sm transition focus-within:border-indigo-500 focus-within:ring-4 focus-within:ring-indigo-500/15">
          <div className="pl-4 text-slate-400">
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

          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Search any product (e.g. Samsung S25, Sony headphones, MacBook Air)..."
            aria-label="Search products"
            className="w-full bg-transparent px-3.5 py-3.5 text-sm text-slate-900 placeholder-slate-400 focus:outline-none sm:text-base"
          />

          {input && (
            <button
              type="button"
              onClick={() => setInput("")}
              aria-label="Clear search"
              className="mr-1 rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
            >
              <svg className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
                <path d="M6.28 5.22a.75.75 0 00-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 101.06 1.06L10 11.06l3.72 3.72a.75.75 0 101.06-1.06L11.06 10l3.72-3.72a.75.75 0 00-1.06-1.06L10 8.94 6.28 5.22z" />
              </svg>
            </button>
          )}

          <div className="m-1.5 flex shrink-0 items-center gap-1.5">
            <button
              type="submit"
              disabled={isLoading || !input.trim()}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {isLoading && activeProvider === "brightdata" ? (
                <>
                  <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white" />
                  Searching
                </>
              ) : (
                "Compare Prices"
              )}
            </button>

            <button
              type="button"
              onClick={handleSerpClick}
              disabled={isLoading || !input.trim()}
              title="Fast 1-3s Google Shopping search via SerpApi"
              className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-600 bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {isLoading && activeProvider === "serp" ? (
                <>
                  <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white" />
                  SERP...
                </>
              ) : (
                "Search with SERP"
              )}
            </button>
          </div>
        </div>
      </form>

      <div className="mx-auto mt-3 flex max-w-3xl flex-wrap items-center justify-center gap-2 text-xs text-slate-500">
        <span>Try:</span>
        {POPULAR_SEARCHES.map((term) => (
          <button
            key={term}
            type="button"
            onClick={() => {
              setInput(term);
              onSearch(term);
            }}
            className="rounded-full border border-slate-200 bg-white px-3 py-1 font-medium text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700"
          >
            {term}
          </button>
        ))}
      </div>
    </div>
  );
}
