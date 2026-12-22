export interface Stock {
  stock_id: string;
  stock_name: string;
  stock_price: string;
  price_change: string;
  volume: string;
  market_cap?: string;
  week_52_range?: string;
  distance_from_high?: string;
  rank?: number;
}

export interface StockDetail extends Stock {
  ai_summary?: string;
  ai_response?: string;
  pros_cons?: string;
  daily_change?: string;
  day_range?: string;
  price_history?: {
    dates: string[];
    prices: number[];
  };
}

export interface CalculatorResult {
  dividend_per_share: number;
  total_dividend: number;
}

export interface PaginationInfo {
  page: number;
  totalPages: number;
  start: number;
  end: number;
}

export interface SearchFilters {
  sortBy: string;
  order: 'asc' | 'desc';
  page: number;
}