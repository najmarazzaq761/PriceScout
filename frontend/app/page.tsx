"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Navbar } from "@/components/Navbar";
import { SearchBar } from "@/components/SearchBar";
import { FilterSortBar } from "@/components/FilterSortBar";
import { ProductCard } from "@/components/ProductCard";
import { ProductSkeletonGrid } from "@/components/ProductSkeleton";
import { PlanId, PricingModal } from "@/components/PricingModal";
import {
  fetchClickStats,
  searchProductsSerp,
  searchProductsStream,
} from "@/lib/api";
import { ALL_STORES } from "@/lib/mock-products";
import {
  SearchProvider,
  SearchResponse,
  SortOption,
  StoreName,
} from "@/types/product";

function PriceComparisonContent() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const initialQuery = searchParams.get("q") ?? "Samsung S25";

  const [query, setQuery] = useState(initialQuery);
  const [provider, setProvider] = useState<SearchProvider>("brightdata");
  const [selectedStores, setSelectedStores] = useState<StoreName[]>(ALL_STORES);
  const [sortBy, setSortBy] = useState<SortOption>("relevance");
  const [results, setResults] = useState<SearchResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isStreaming, setIsStreaming] = useState(false);
  const [totalClicks, setTotalClicks] = useState<number | null>(null);
  const [isPricingOpen, setIsPricingOpen] = useState(false);
  const [currentPlan, setCurrentPlan] = useState<PlanId>("free");

  useEffect(() => {
    fetchClickStats().then((count) => {
      if (count !== null) setTotalClicks(count);
    });
  }, []);

  useEffect(() => {
    if (provider === "serp") {
      let cancelled = false;
      searchProductsSerp({
        q: query,
        stores: selectedStores,
        sort: sortBy,
      }).then((data) => {
        if (!cancelled) {
          setResults(data);
          setIsLoading(false);
          setIsStreaming(false);
        }
      });
      return () => {
        cancelled = true;
      };
    }

    const cancelStream = searchProductsStream(
      {
        q: query,
        stores: selectedStores,
        sort: sortBy,
      },
      {
        onUpdate: (data) => {
          setResults(data);
          setIsLoading(false);
          setIsStreaming((data.pendingStores?.length ?? 0) > 0);
        },
        onDone: () => {
          setIsLoading(false);
          setIsStreaming(false);
        },
      }
    );

    return () => {
      cancelStream();
    };
  }, [query, provider, selectedStores, sortBy]);

  const updateUrl = (newQuery: string) => {
    const params = new URLSearchParams();
    if (newQuery.trim()) params.set("q", newQuery.trim());
    router.replace(`/?${params.toString()}`, { scroll: false });
  };

  const handleSearch = (
    newQuery: string,
    selectedProvider: SearchProvider = provider
  ) => {
    setIsLoading(true);
    setProvider(selectedProvider);
    setQuery(newQuery);
    updateUrl(newQuery);
  };

  const handleToggleStore = (store: StoreName) => {
    setIsLoading(true);
    setSelectedStores((prev) => {
      if (prev.includes(store)) {
        // Keep at least 1 store selected
        return prev.length > 1 ? prev.filter((s) => s !== store) : prev;
      }
      return [...prev, store];
    });
  };

  const handleSelectAllStores = () => {
    setIsLoading(true);
    setSelectedStores(ALL_STORES);
  };

  return (
    <div className="flex min-h-screen flex-col">
      <Navbar
        dataSource={results?.source}
        currentPlan={currentPlan}
        onOpenPricing={() => setIsPricingOpen(true)}
      />

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6 lg:px-8">
        {/* Hero Search Section */}
        <section className="mb-8 text-center">
          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
            Find the lowest price across{" "}
            <span className="text-indigo-600">every store</span>
          </h1>
          <p className="mx-auto mt-2.5 max-w-2xl text-sm text-slate-600 sm:text-base">
            Search once to compare real-time listings, ratings, and shipping
            options from Amazon, Walmart, eBay, and TikTok Shop.
          </p>

          <div className="mt-6">
            <SearchBar
              initialQuery={query}
              onSearch={handleSearch}
              isLoading={isLoading}
              activeProvider={provider}
            />
          </div>
        </section>

        {/* Filters & Sort */}
        <section className="mb-6">
          <FilterSortBar
            selectedStores={selectedStores}
            onToggleStore={handleToggleStore}
            onSelectAllStores={handleSelectAllStores}
            sortBy={sortBy}
            onSortChange={(newSort) => {
              setSortBy(newSort);
            }}
            totalResults={results?.totalResults ?? 0}
            lowestPrice={results?.lowestPrice ?? null}
          />
        </section>

        {/* Results Grid */}
        <section aria-live="polite">
          {totalClicks !== null && (
            <div className="mb-4 flex items-center justify-between rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs text-slate-600">
              <span>
                Engine:{" "}
                <strong className="text-slate-900">
                  {provider === "serp" ? "SerpApi (Google Shopping)" : "Bright Data"}
                </strong>
              </span>
              <span>
                Tracked Store Visits:{" "}
                <strong className="text-indigo-600">{totalClicks}</strong>
              </span>
            </div>
          )}

          {isStreaming && results?.pendingStores && results.pendingStores.length > 0 && (
            <div className="mb-4 flex items-center gap-2.5 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-xs font-medium text-indigo-800">
              <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-indigo-300 border-t-indigo-600" />
              <span>
                Showing results from{" "}
                <strong>
                  {results.completedStores?.join(", ") || "completed stores"}
                </strong>{" "}
                · Still fetching{" "}
                <strong>{results.pendingStores.join(", ")}</strong>...
              </span>
            </div>
          )}

          {isLoading ? (
            <ProductSkeletonGrid count={8} />
          ) : results && results.products.length > 0 ? (
            <>
              <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
                {results.products.map((product) => (
                  <ProductCard
                    key={product.id}
                    product={product}
                    isBestPrice={
                      results.lowestPrice !== null &&
                      product.price === results.lowestPrice
                    }
                    query={query}
                    isLive={results.source === "live"}
                    onOutboundClick={() =>
                      setTotalClicks((prev) => (prev !== null ? prev + 1 : 1))
                    }
                  />
                ))}
              </div>
            </>
          ) : (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center">
              <p className="text-base font-semibold text-slate-800">
                No matching products found
              </p>
              <p className="mt-1 text-sm text-slate-500">
                Try searching with another keyword or enabling more stores.
              </p>
            </div>
          )}
        </section>
      </main>

      <footer className="border-t border-slate-200 bg-white py-5 text-center text-xs text-slate-500">
        PriceScout · Real-Time Product Aggregator · Ready for FastAPI + Bright
        Data integration
      </footer>

      <PricingModal
        isOpen={isPricingOpen}
        onClose={() => setIsPricingOpen(false)}
        currentPlan={currentPlan}
        onPlanActivated={(plan) => setCurrentPlan(plan)}
      />
    </div>
  );
}

export default function HomePage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-7xl px-4 py-12">
          <ProductSkeletonGrid count={8} />
        </div>
      }
    >
      <PriceComparisonContent />
    </Suspense>
  );
}
