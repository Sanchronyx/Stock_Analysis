import axios from 'axios';
import { Stock, StockDetail, CalculatorResult } from '../types/stock';

const api = axios.create({
  baseURL: '/api',
  timeout: 90000, // 90 seconds for API requests (increased from 60s for AI endpoints)
});

// Add auth token to requests
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('auth_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => Promise.reject(error)
);

export const stockApi = {
  // Get all stocks for search
  getAllStocks: async (): Promise<Stock[]> => {
    const response = await api.get('/get-stock-data');
    return response.data;
  },

  // Get paginated stock list
  getStockList: async (page = 1, sortBy = 'rank', order = 'asc'): Promise<{
    stocks: Stock[];
    page: number;
    totalPages: number;
    start: number;
  }> => {
    const response = await api.get('/stock-list', {
      params: { page, sort_by: sortBy, order }
    });
    return response.data;
  },

  // Get top 12 stocks
  getTop12Stocks: async (): Promise<Stock[]> => {
    const response = await api.get('/top12');
    return response.data;
  },

  // Get stock detail
  getStockDetail: async (stockId: string): Promise<StockDetail> => {
    const response = await api.get(`/stock/${stockId}`);
    return response.data;
  },

  // Calculate dividend
  calculateDividend: async (stockPrice: number, shares: number, yieldRate: number): Promise<CalculatorResult> => {
    const response = await api.post('/calculator', {
      stock_price: stockPrice,
      shares,
      yield: yieldRate
    });
    return response.data.data;
  },

  // Regenerate AI insight
  regenerateAI: async (stockId: string): Promise<void> => {
    await api.post(`/regenerate/${stockId}`);
  },

  // Search stocks
  searchStocks: async (query: string): Promise<Stock[]> => {
    const stocks = await stockApi.getAllStocks();
    return stocks.filter(stock =>
      stock.stock_id.toLowerCase().includes(query.toLowerCase()) ||
      stock.stock_name.toLowerCase().includes(query.toLowerCase())
    ).slice(0, 10);
  },

  // Get Taiwan stock recommendation
  getTaiwanStockRecommendation: async (stockId: string): Promise<{
    stock_id: string;
    stock_name: string;
    current_price: string;
    recommendation: string;
    market_context: string;
    analysis_type: string;
    timestamp: string;
    currency: string;
  }> => {
    const response = await api.get(`/taiwan-stock-recommendation/${stockId}`);
    return response.data;
  },

  // Get Taiwan stock target price (educational)
  getTaiwanStockPrediction: async (stockId: string): Promise<{
    stock_id: string;
    stock_name: string;
    current_price: string;
    next_day_prediction: string;
    three_day_prediction: string;
    target_price: string;
    reasoning: string;
    rating: string;
    risk_level: string;
    market: string;
    timestamp: string;
    disclaimer: string;
  }> => {
    const response = await api.get(`/taiwan-stock-prediction/${stockId}`);
    return response.data;
  }
};

export default api;