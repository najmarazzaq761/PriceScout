export type StoreName = string;

export type SearchProvider = "brightdata" | "serp";

export type SortOption = "price_asc" | "price_desc" | "rating_desc" | "relevance";

export interface Product {
  id: string;
  title: string;
  price: number;
  originalPrice?: number | null;
  currency: string;
  store: StoreName;
  rating?: number | null;
  reviewCount?: number | null;
  imageUrl: string;
  productUrl: string;
  shipping?: string | null;
  inStock: boolean;
  condition?: "New" | "Refurbished" | "Used" | null;
  redirectSig?: string | null;
}

export interface SearchResponse {
  query: string;
  page: number;
  pageSize: number;
  totalResults: number;
  totalPages: number;
  storesQueried: StoreName[];
  lowestPrice: number | null;
  products: Product[];
  source: "live" | "mock";
  completedStores?: StoreName[];
  pendingStores?: StoreName[];
  storeErrors?: Partial<Record<StoreName, string>>;
}

export interface SearchParams {
  q: string;
  page?: number;
  stores?: StoreName[];
  sort?: SortOption;
}
