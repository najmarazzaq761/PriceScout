import React from "react";
import { getTrackedProductUrl } from "@/lib/api";
import { Product } from "@/types/product";

interface ProductCardProps {
  product: Product;
  isBestPrice: boolean;
  query: string;
  isLive: boolean;
  onOutboundClick?: () => void;
}

const STORE_BADGE_STYLES: Record<string, string> = {
  Amazon: "bg-amber-100 text-amber-900 border-amber-200",
  Walmart: "bg-blue-100 text-blue-900 border-blue-200",
  eBay: "bg-rose-100 text-rose-900 border-rose-200",
  "TikTok Shop": "bg-slate-900 text-white border-slate-800",
};

const DEFAULT_STORE_BADGE = "bg-slate-100 text-slate-800 border-slate-200";

export function ProductCard({
  product,
  isBestPrice,
  query,
  isLive,
  onOutboundClick,
}: ProductCardProps) {
  const trackedUrl = getTrackedProductUrl(product, query, isLive);
  const discountPercent =
    product.originalPrice && product.originalPrice > product.price
      ? Math.round(
          ((product.originalPrice - product.price) / product.originalPrice) * 100
        )
      : null;

  return (
    <article
      className={`group flex flex-col overflow-hidden rounded-2xl border bg-white transition duration-200 hover:-translate-y-0.5 hover:shadow-md ${
        isBestPrice
          ? "border-emerald-400 ring-1 ring-emerald-400/40"
          : "border-slate-200"
      }`}
    >
      <div className="relative aspect-[4/3] w-full overflow-hidden bg-slate-100">
        {/* Using standard img so external scraped URLs from any domain render without next.config domain errors */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={product.imageUrl}
          alt={product.title}
          className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
        />

        <span
          className={`absolute left-3 top-3 rounded-full border px-2.5 py-0.5 text-xs font-semibold shadow-xs ${
            STORE_BADGE_STYLES[product.store] ?? DEFAULT_STORE_BADGE
          }`}
        >
          {product.store}
        </span>

        {isBestPrice && (
          <span className="absolute right-3 top-3 rounded-full bg-emerald-600 px-2.5 py-0.5 text-xs font-semibold text-white shadow-xs">
            Best Price
          </span>
        )}

        {discountPercent !== null && (
          <span className="absolute bottom-3 left-3 rounded-md bg-rose-600 px-2 py-0.5 text-xs font-bold text-white">
            -{discountPercent}%
          </span>
        )}
      </div>

      <div className="flex flex-1 flex-col p-4">
        <div className="mb-1.5 flex items-center justify-between gap-2 text-xs text-slate-500">
          <span>{product.condition ?? "New"}</span>
          {product.rating != null && (
            <span className="flex items-center gap-1 font-medium text-slate-700">
              <span className="text-amber-500">★</span>
              {product.rating.toFixed(1)}
              {product.reviewCount != null && (
                <span className="text-slate-400">
                  ({product.reviewCount.toLocaleString()})
                </span>
              )}
            </span>
          )}
        </div>

        <h3 className="line-clamp-2 text-sm font-semibold leading-snug text-slate-900">
          {product.title}
        </h3>

        <div className="mt-auto pt-4">
          <div className="flex items-baseline gap-2">
            <span className="text-xl font-bold text-slate-900">
              ${product.price.toFixed(2)}
            </span>
            {product.originalPrice && product.originalPrice > product.price && (
              <span className="text-xs text-slate-400 line-through">
                ${product.originalPrice.toFixed(2)}
              </span>
            )}
          </div>

          <p className="mt-1 text-xs text-slate-500">
            {product.shipping ?? "Standard Shipping"}
            {!product.inStock && (
              <span className="ml-2 font-medium text-rose-600">Out of stock</span>
            )}
          </p>

          <a
            href={trackedUrl}
            target="_blank"
            rel="noopener noreferrer"
            onClick={onOutboundClick}
            className="mt-3 flex w-full items-center justify-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-indigo-600"
          >
            View on {product.store}
            <svg
              className="h-3.5 w-3.5"
              fill="none"
              viewBox="0 0 24 24"
              strokeWidth={2}
              stroke="currentColor"
              aria-hidden="true"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M13.5 6H5.25A2.25 2.25 0 003 8.25v10.5A2.25 2.25 0 005.25 21h10.5A2.25 2.25 0 0018 18.75V10.5m-10.5 6L21 3m0 0h-5.25M21 3v5.25"
              />
            </svg>
          </a>
        </div>
      </div>
    </article>
  );
}
