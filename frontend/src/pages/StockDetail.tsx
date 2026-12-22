import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import {
  ArrowLeft,
  RefreshCw,
  Lightbulb,
  TrendingUp,
  AlertTriangle,
  DollarSign,
  Percent,
  BarChart3
} from 'lucide-react'
import { stockApi } from '../services/api'
import { StockDetail as StockDetailType } from '../types/stock'
import StockChart from '../components/charts/StockChart'

const StockDetail = () => {
  const { stockId } = useParams<{ stockId: string }>()
  const navigate = useNavigate()
  
  const [stock, setStock] = useState<StockDetailType | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isRegenerating, setIsRegenerating] = useState(false)
  const [error, setError] = useState<string>('')

  useEffect(() => {
    if (stockId) {
      fetchStockDetail(stockId)
    }
  }, [stockId])

  const fetchStockDetail = async (id: string) => {
    setIsLoading(true)
    setError('')
    
    try {
      const data = await stockApi.getStockDetail(id)
      setStock(data)
    } catch (err) {
      setError('Failed to load stock details. Please try again.')
      console.error('Error fetching stock detail:', err)
    } finally {
      setIsLoading(false)
    }
  }


  const handleRegenerateAI = async () => {
    if (!stockId) return

    setIsRegenerating(true)
    try {
      await stockApi.regenerateAI(stockId)
      await fetchStockDetail(stockId)
    } catch (err) {
      console.error('Error regenerating AI insight:', err)
    } finally {
      setIsRegenerating(false)
    }
  }


  if (isLoading) {
    return (
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-center py-20">
          <div className="text-center">
            <div className="w-16 h-16 border-4 border-cyan-400 border-t-transparent rounded-full animate-spin mx-auto mb-4"></div>
            <p className="text-gray-600">Loading stock details...</p>
          </div>
        </div>
      </div>
    )
  }

  if (error || !stock) {
    return (
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="bg-red-50 border border-red-200 rounded-lg p-6 text-center">
          <p className="text-red-700">{error || 'Stock not found'}</p>
          <div className="mt-4 space-x-4">
            <button 
              onClick={() => stockId && fetchStockDetail(stockId)}
              className="btn-primary"
            >
              Try Again
            </button>
            <button 
              onClick={() => navigate('/stock-list')}
              className="btn-secondary"
            >
              Back to Stock List
            </button>
          </div>
        </div>
      </div>
    )
  }


  // Extract current price from AI response
  const getCurrentPrice = () => {
    try {
      const jsonMatch = stock.ai_response?.match(/\{[\s\S]*\}/)
      if (jsonMatch) {
        const data = JSON.parse(jsonMatch[0])
        return data.prices?.current_price || stock.stock_price
      }
    } catch (e) {
      // Fall back to stock.stock_price
    }
    return stock.stock_price
  }

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
      {/* Header */}
      <div className="mb-8">
        <button
          onClick={() => navigate(-1)}
          className="flex items-center text-gray-600 hover:text-gray-800 mb-6 transition-colors duration-200"
        >
          <ArrowLeft className="w-5 h-5 mr-2" />
          Back
        </button>

        <div className="bg-white rounded-2xl shadow-xl p-8">
          <div className="flex items-center justify-between mb-6">
            <div>
              <h1 className="text-4xl font-bold text-gray-900 mb-2">
                {stock.stock_name} ({stock.stock_id})
              </h1>
              <p className="text-xl text-gray-600">Stock Analysis & Investment Insights</p>
            </div>
            <button
              onClick={handleRegenerateAI}
              disabled={isRegenerating}
              className="flex items-center px-4 py-2 bg-cyan-500 hover:bg-cyan-600 text-white rounded-lg transition-colors duration-200 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <RefreshCw className={`w-4 h-4 mr-2 ${isRegenerating ? 'animate-spin' : ''}`} />
              {isRegenerating ? 'Regenerating...' : 'Regenerate AI Insight'}
            </button>
          </div>

          {/* Stock Metrics */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-6 mb-6">
            <div className="bg-green-50 rounded-xl p-4 border border-green-200">
              <div className="flex items-center mb-2">
                <DollarSign className="w-5 h-5 text-green-600 mr-2" />
                <span className="text-sm font-medium text-green-800">Stock Price</span>
              </div>
              <p className="text-2xl font-bold text-green-700">{getCurrentPrice()}</p>
            </div>
            
            <div className="bg-blue-50 rounded-xl p-4 border border-blue-200">
              <div className="flex items-center mb-2">
                <Percent className="w-5 h-5 text-blue-600 mr-2" />
                <span className="text-sm font-medium text-blue-800">Daily Change</span>
              </div>
              <p className="text-2xl font-bold text-blue-700">{stock.daily_change || 'N/A'}</p>
            </div>

            <div className="bg-purple-50 rounded-xl p-4 border border-purple-200">
              <div className="flex items-center mb-2">
                <TrendingUp className="w-5 h-5 text-purple-600 mr-2" />
                <span className="text-sm font-medium text-purple-800">Volume</span>
              </div>
              <p className="text-2xl font-bold text-purple-700">{stock.volume || 'N/A'}</p>
            </div>

            <div className="bg-orange-50 rounded-xl p-4 border border-orange-200">
              <div className="flex items-center mb-2">
                <BarChart3 className="w-5 h-5 text-orange-600 mr-2" />
                <span className="text-sm font-medium text-orange-800">Day Range</span>
              </div>
              <p className="text-2xl font-bold text-orange-700">{stock.day_range || 'N/A'}</p>
            </div>
          </div>
        </div>
      </div>

      {/* AI Investment Suggestion with Price Prediction */}
      <div className="bg-white rounded-2xl shadow-xl p-8 mb-8">
        <div className="flex items-center mb-6">
          <Lightbulb className="w-6 h-6 text-cyan-500 mr-3" />
          <h2 className="text-2xl font-bold text-gray-900">💡 AI Investment Analysis & Price Prediction</h2>
          <div className="ml-2 px-2 py-1 bg-cyan-100 text-cyan-700 text-xs font-semibold rounded-full">
            Signal-Powered
          </div>
        </div>

        {stock.ai_response ? (() => {
          // Try to parse JSON format first
          try {
            const jsonMatch = stock.ai_response.match(/\{[\s\S]*\}/)
            if (jsonMatch) {
              const data = JSON.parse(jsonMatch[0])
              return (
                <>
                  {/* Price Cards - Prominent Display */}
                  {data.prices && (
                    <div className="grid md:grid-cols-3 gap-6 mb-6">
                      <div className="bg-gradient-to-br from-blue-50 to-blue-100 rounded-xl p-6 border-2 border-blue-200">
                        <div className="text-sm font-semibold text-blue-800 mb-2">Current Price</div>
                        <div className="text-4xl font-bold text-blue-600">
                          {data.prices.current_price}
                        </div>
                      </div>
                      <div className="bg-gradient-to-br from-green-50 to-emerald-100 rounded-xl p-6 border-2 border-green-200">
                        <div className="text-sm font-semibold text-gray-700 mb-2">Next-Day Prediction</div>
                        <div className={`text-4xl font-bold ${
                          (() => {
                            const currentPrice = parseFloat((data.prices.current_price || '0').replace(/[^0-9.]/g, ''))
                            const nextDayPrice = parseFloat((data.prices.next_day_prediction || data.prices.predicted_price || '0').replace(/[^0-9.]/g, ''))
                            return nextDayPrice > currentPrice ? 'text-red-600' : nextDayPrice < currentPrice ? 'text-green-600' : 'text-gray-600'
                          })()
                        }`}>
                          {data.prices.next_day_prediction || data.prices.predicted_price}
                        </div>
                        <div className="text-xs text-gray-600 mt-2">1-day forecast</div>
                      </div>
                      <div className="bg-gradient-to-br from-purple-50 to-purple-100 rounded-xl p-6 border-2 border-purple-200">
                        <div className="text-sm font-semibold text-gray-700 mb-2">3-Day Prediction</div>
                        <div className={`text-4xl font-bold ${
                          (() => {
                            const currentPrice = parseFloat((data.prices.current_price || '0').replace(/[^0-9.]/g, ''))
                            const threeDayPrice = parseFloat((data.prices.three_day_prediction || '0').replace(/[^0-9.]/g, ''))
                            return threeDayPrice > currentPrice ? 'text-red-600' : threeDayPrice < currentPrice ? 'text-green-600' : 'text-gray-600'
                          })()
                        }`}>
                          {data.prices.three_day_prediction || 'N/A'}
                        </div>
                        <div className="text-xs text-gray-600 mt-2">3-day forecast</div>
                      </div>
                    </div>
                  )}

                  {/* Rating, Risk, Time Horizon */}
                  <div className="flex flex-wrap gap-3 mb-6">
                    {data.rating && (
                      <div className="inline-block px-4 py-2 bg-cyan-600 text-white font-semibold rounded-full text-sm">
                        {data.rating}
                      </div>
                    )}
                    {data.risk_level && (
                      <div className="inline-block px-4 py-2 bg-orange-100 text-orange-800 font-semibold rounded-full text-sm border border-orange-300">
                        Risk: {data.risk_level}
                      </div>
                    )}
                    {data.time_horizon && (
                      <div className="inline-block px-4 py-2 bg-purple-100 text-purple-800 font-semibold rounded-full text-sm border border-purple-300">
                        {data.time_horizon}
                      </div>
                    )}
                  </div>

                  {/* Investment Reasons */}
                  <div className="bg-cyan-50 rounded-xl p-6 border-l-4 border-cyan-400 mb-6">
                    <h4 className="font-semibold text-gray-800 mb-3">Investment Reasons:</h4>
                    <ul className="space-y-2">
                      {data.reasons?.map((reason: string, idx: number) => (
                        <li key={idx} className="flex items-start">
                          <div className="w-2 h-2 bg-cyan-500 rounded-full mt-2 mr-3 flex-shrink-0"></div>
                          <span className="text-gray-700">{reason}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  {/* Additional Details */}
                  {(data.position_size || data.targets) && (
                    <div className="bg-gray-50 rounded-xl p-4 space-y-2">
                      {data.position_size && (
                        <div className="text-sm">
                          <span className="font-semibold text-gray-700">Position Size:</span>{' '}
                          <span className="text-gray-600">{data.position_size}</span>
                        </div>
                      )}
                      {data.targets && (
                        <>
                          <div className="text-sm">
                            <span className="font-semibold text-gray-700">Entry:</span>{' '}
                            <span className="text-gray-600">{data.targets.entry}</span>
                          </div>
                          <div className="text-sm">
                            <span className="font-semibold text-gray-700">Stop Loss:</span>{' '}
                            <span className="text-gray-600">{data.targets.stop_loss}</span>
                          </div>
                          <div className="text-sm">
                            <span className="font-semibold text-gray-700">Target:</span>{' '}
                            <span className="text-gray-600">{data.targets.target}</span>
                          </div>
                        </>
                      )}
                    </div>
                  )}
                </>
              )
            }
          } catch (e) {
            // Fall through to text rendering
          }

          // Fallback: render as text
          return (
            <div className="bg-cyan-50 rounded-xl p-6 border-l-4 border-cyan-400">
              <div className="text-gray-700 leading-relaxed space-y-4">
                {stock.ai_response.split('\n').map((line, index) => {
                  const trimmedLine = line.trim()
                  if (trimmedLine.startsWith('-')) {
                    return (
                      <div key={index} className="flex items-start ml-4">
                        <div className="w-2 h-2 bg-cyan-500 rounded-full mt-2 mr-3 flex-shrink-0"></div>
                        <span>{trimmedLine.substring(1).trim()}</span>
                      </div>
                    )
                  } else if (trimmedLine) {
                    return <p key={index} className="font-medium">{trimmedLine}</p>
                  }
                  return null
                })}
              </div>
            </div>
          )
        })() : (
          <div className="bg-cyan-50 rounded-xl p-6 border-l-4 border-cyan-400">
            <p className="italic text-gray-600">Generating investment analysis with advanced signal intelligence...</p>
          </div>
        )}
      </div>

      {/* Stock Chart */}
      {stock.price_history && (
        <StockChart
          dates={stock.price_history.dates}
          prices={stock.price_history.prices}
          stockName={stock.stock_name}
        />
      )}
    </div>
  )
}

export default StockDetail