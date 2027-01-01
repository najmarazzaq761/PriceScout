import { Product, SearchParams, SearchResponse, SortOption, StoreName } from "@/types/product";
import { ALL_STORES, MOCK_PRODUCTS } from "./mock-products";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const PAGE_SIZE = 100;

function filterAndSortMock(params: SearchParams): SearchResponse {
  const query = params.q.trim();
  const page = Math.max(1, params.page ?? 1);
  const selectedStores: StoreName[] =
    params.stores && params.stores.length > 0 ? params.stores : ALL_STORES;
  const sort: SortOption = params.sort ?? "price_asc";

  const tokens = query.toLowerCase().split(/\s+/).filter(Boolean);

  let matched = MOCK_PRODUCTS.filter((item) => {
    const storeOk = selectedStores.includes(item.store);
    if (!storeOk) return false;
    if (tokens.length === 0) return true;
    const haystack = `${item.title} ${item.store}`.toLowerCase();
    return tokens.some((t) => haystack.includes(t));
  });

  // If a custom query doesn't match the sample catalog, generate realistic
  // cross-store preview cards so any search can be tested in UI-only mode.
  if (matched.length === 0 && query.length > 0) {
    const basePrice = 99 + (query.length * 17) % 450;
    matched = selectedStores.map((store, idx) => {
      const priceOffset = (idx % 3) * 14 - 12;
      const price = Number((basePrice + priceOffset).toFixed(2));
      return {
        id: `preview-${store.toLowerCase().replace(/\s+/g, "-")}-${idx}`,
        title: `${query} — ${store} Edition (Preview Listing)`,
        price,
        originalPrice: Number((price * 1.15).toFixed(2)),
        currency: "USD",
        store,
        rating: Number((4.4 + (idx % 5) * 0.1).toFixed(1)),
        reviewCount: 120 + idx * 85,
        imageUrl: "https://images.unsplash.com/photo-1523275335684-37898b6baf30?auto=format&fit=crop&w=500&q=80",
        productUrl: `https://www.google.com/search?q=${encodeURIComponent(`${query} ${store}`)}`,
        shipping: idx % 2 === 0 ? "Free Shipping" : "2-Day Delivery",
        inStock: true,
        condition: idx === 2 ? "Refurbished" : "New",
      };
    });
  }

  matched = [...matched].sort((a, b) => {
    switch (sort) {
      case "price_asc":
        return a.price - b.price;
      case "price_desc":
        return b.price - a.price;
      case "rating_desc":
        return (b.rating ?? 0) - (a.rating ?? 0);
      case "relevance":
      default:
        return 0;
    }
  });

  const totalResults = matched.length;
  const totalPages = Math.max(1, Math.ceil(totalResults / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const start = (safePage - 1) * PAGE_SIZE;
  const products = matched.slice(start, start + PAGE_SIZE);
  const lowestPrice =
    matched.length > 0 ? Math.min(...matched.map((p) => p.price)) : null;

  return {
    query,
    page: safePage,
    pageSize: PAGE_SIZE,
    totalResults,
    totalPages,
    storesQueried: selectedStores,
    lowestPrice,
    products,
    source: "mock",
  };
}

export async function searchProducts(params: SearchParams): Promise<SearchResponse> {
  const url = new URL("/api/products/search", API_BASE_URL);
  url.searchParams.set("q", params.q.trim());
  url.searchParams.set("page", "1");
  url.searchParams.set("page_size", String(PAGE_SIZE));
  if (params.sort) {
    url.searchParams.set("sort", params.sort);
  }
  if (params.stores && params.stores.length > 0) {
    url.searchParams.set("stores", params.stores.join(","));
  }

  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 90000);

    const res = await fetch(url.toString(), {
      method: "GET",
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });
    clearTimeout(timeoutId);

    if (!res.ok) {
      throw new Error(`Backend responded with ${res.status}`);
    }

    const data = (await res.json()) as SearchResponse;
    return { ...data, source: "live" };
  } catch {
    // Backend is not connected yet — return local mock results seamlessly.
    return filterAndSortMock(params);
  }
}

export interface StreamCallbacks {
  onUpdate: (data: SearchResponse) => void;
  onDone: () => void;
}

export function searchProductsStream(
  params: SearchParams,
  callbacks: StreamCallbacks
): () => void {
  const url = new URL("/api/products/search/stream", API_BASE_URL);
  url.searchParams.set("q", params.q.trim());
  url.searchParams.set("page", "1");
  url.searchParams.set("page_size", String(PAGE_SIZE));
  if (params.sort) {
    url.searchParams.set("sort", params.sort);
  }
  if (params.stores && params.stores.length > 0) {
    url.searchParams.set("stores", params.stores.join(","));
  }

  let closed = false;
  let receivedAny = false;
  const eventSource = new EventSource(url.toString());

  eventSource.addEventListener("store_result", (event) => {
    if (closed) return;
    receivedAny = true;
    const data = JSON.parse((event as MessageEvent).data) as SearchResponse;
    callbacks.onUpdate({ ...data, source: "live" });
  });

  eventSource.addEventListener("done", () => {
    if (closed) return;
    closed = true;
    eventSource.close();
    callbacks.onDone();
  });

  eventSource.onerror = () => {
    if (closed) return;
    closed = true;
    eventSource.close();
    if (!receivedAny) {
      // Backend unreachable — fall back to mock data cleanly.
      callbacks.onUpdate(filterAndSortMock(params));
    }
    callbacks.onDone();
  };

  return () => {
    closed = true;
    eventSource.close();
  };
}

export async function searchProductsSerp(
  params: SearchParams
): Promise<SearchResponse> {
  const url = new URL("/api/products/search/serp", API_BASE_URL);
  url.searchParams.set("q", params.q.trim());
  url.searchParams.set("page", "1");
  url.searchParams.set("page_size", String(PAGE_SIZE));
  if (params.sort) {
    url.searchParams.set("sort", params.sort);
  }
  if (params.stores && params.stores.length > 0 && params.stores.length < ALL_STORES.length) {
    url.searchParams.set("stores", params.stores.join(","));
  }

  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 25000);

    const res = await fetch(url.toString(), {
      method: "GET",
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });
    clearTimeout(timeoutId);

    if (!res.ok) {
      throw new Error(`SerpApi backend responded with ${res.status}`);
    }

    const data = (await res.json()) as SearchResponse;
    return { ...data, source: "live" };
  } catch {
    return filterAndSortMock(params);
  }
}

export function getTrackedProductUrl(
  product: Product,
  query: string,
  isLive: boolean
): string {
  if (!isLive || !product.redirectSig) {
    return product.productUrl;
  }
  const url = new URL("/api/go", API_BASE_URL);
  url.searchParams.set("url", product.productUrl);
  url.searchParams.set("sig", product.redirectSig);
  url.searchParams.set("store", product.store);
  url.searchParams.set("product_id", product.id);
  url.searchParams.set("title", product.title.slice(0, 120));
  url.searchParams.set("q", query.trim());
  return url.toString();
}

export async function fetchClickStats(): Promise<number | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/analytics/clicks`);
    if (!res.ok) return null;
    const data = (await res.json()) as { totalClicks?: number };
    return typeof data.totalClicks === "number" ? data.totalClicks : null;
  } catch {
    return null;
  }
}

export interface CreateTransactionResponse {
  transactionId: string;
  status: string;
  checkoutUrl?: string | null;
}

export async function createPaddleTransaction(
  customerEmail?: string
): Promise<CreateTransactionResponse> {
  const res = await fetch(`${API_BASE_URL}/api/payments/create-transaction`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ customerEmail: customerEmail || null }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Payment API error (${res.status})`);
  }

  return (await res.json()) as CreateTransactionResponse;
}

export async function getPaddleTransactionStatus(
  transactionId: string
): Promise<{ transactionId: string; status: string; paid: boolean }> {
  const res = await fetch(
    `${API_BASE_URL}/api/payments/status/${encodeURIComponent(transactionId)}`
  );
  if (!res.ok) {
    throw new Error(`Status check failed (${res.status})`);
  }
  return (await res.json()) as {
    transactionId: string;
    status: string;
    paid: boolean;
  };
}
