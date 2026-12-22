import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { Award, ExternalLink } from 'lucide-react'
import { stockApi } from '../services/api'
import { Stock } from '../types/stock'

const Top12 = () => {
  const [stocks, setStocks] = useState<Stock[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string>('')
  const navigate = useNavigate()

  useEffect(() => {
    fetchTop12Stocks()
  }, [])

  const fetchTop12Stocks = async () => {
    setIsLoading(true)
    setError('')
    
    try {
      const data = await stockApi.getTop12Stocks()
      setStocks(data)
    } catch (err) {
      setError('Failed to load top stocks. Please try again.')
      console.error('Error fetching top 12 stocks:', err)
    } finally {
      setIsLoading(false)
    }
  }

  const handleStockClick = (stockId: string) => {
    navigate(`/stock/${stockId}`)
  }

  const getRankColor = (index: number) => {
    if (index === 0) return 'from-yellow-400 to-yellow-600 text-yellow-900'
    if (index === 1) return 'from-gray-300 to-gray-500 text-gray-800'
    if (index === 2) return 'from-amber-600 to-amber-800 text-amber-100'
    return 'from-blue-400 to-blue-600 text-blue-100'
  }

  const getRankIcon = (index: number) => {
    if (index < 3) return '🏆'
    if (index < 6) return '🥉'
    return '⭐'
  }

  if (isLoading) {
    return (
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-center py-20">
          <div className="text-center">
            <div className="w-16 h-16 border-4 border-cyan-400 border-t-transparent rounded-full animate-spin mx-auto mb-4"></div>
            <p className="text-gray-600">Loading top performing stocks...</p>
          </div>
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="bg-red-50 border border-red-200 rounded-lg p-6 text-center">
          <p className="text-red-700">{error}</p>
          <button 
            onClick={fetchTop12Stocks}
            className="mt-4 btn-primary"
          >
            Try Again
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
      {/* Header */}
      <div className="text-center mb-12">
        <div className="flex justify-center mb-6">
          <div className="w-20 h-20 bg-gradient-to-br from-green-400 to-green-600 rounded-full flex items-center justify-center">
            <Award className="w-10 h-10 text-white" />
          </div>
        </div>
        <h1 className="text-4xl font-bold text-gray-900 mb-4">
          📈 Top 12 Taiwan Stocks
        </h1>
        <p className="text-xl text-gray-600 max-w-3xl mx-auto">
          Discover top-performing stocks from the Taiwan Stock Exchange with real-time market data
        </p>
      </div>

      {/* Top 3 Featured Stocks */}
      <div className="grid lg:grid-cols-3 gap-8 mb-12">
        {stocks.slice(0, 3).map((stock, index) => (
          <div
            key={stock.stock_id}
            onClick={() => handleStockClick(stock.stock_id)}
            className="group cursor-pointer"
          >
            <div className="relative bg-white rounded-2xl shadow-xl overflow-hidden transform hover:scale-105 transition-all duration-300 hover:shadow-2xl">
              {/* Rank Badge */}
              <div className={`absolute top-4 left-4 w-12 h-12 rounded-full bg-gradient-to-br ${getRankColor(index)} flex items-center justify-center font-bold text-lg shadow-lg`}>
                #{index + 1}
              </div>
              
              {/* Trophy/Medal Icon */}
              <div className="absolute top-4 right-4 text-3xl">
                {getRankIcon(index)}
              </div>

              <div className="p-8 pt-20">
                <h3 className="text-2xl font-bold text-gray-900 mb-2 group-hover:text-cyan-600 transition-colors duration-200">
                  {stock.stock_name}
                </h3>
                <p className="text-lg text-gray-600 mb-6 font-semibold">
                  Stock ID: {stock.stock_id}
                </p>

                <div className="space-y-4">
                  <div className="flex justify-between items-center p-3 bg-gray-50 rounded-lg">
                    <span className="text-gray-700 font-medium">Stock Price:</span>
                    <span className="text-lg font-bold text-green-600">{stock.stock_price}</span>
                  </div>

                  <div className="flex justify-between items-center p-3 bg-blue-50 rounded-lg">
                    <span className="text-gray-700 font-medium">Daily Change:</span>
                    <span className={`text-lg font-bold ${stock.price_change?.startsWith('+') ? 'text-green-600' : stock.price_change?.startsWith('-') ? 'text-red-600' : 'text-blue-600'}`}>{stock.price_change}</span>
                  </div>

                  <div className="flex justify-between items-center p-3 bg-purple-50 rounded-lg">
                    <span className="text-gray-700 font-medium">Volume:</span>
                    <span className="text-lg font-bold text-purple-600">{stock.volume}</span>
                  </div>

                  <div className="flex justify-between items-center p-3 bg-orange-50 rounded-lg">
                    <span className="text-gray-700 font-medium">Rank:</span>
                    <span className="text-lg font-bold text-orange-600">#{stock.rank}</span>
                  </div>
                </div>

                <div className="mt-6 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity duration-300">
                  <ExternalLink className="w-5 h-5 text-cyan-500" />
                  <span className="ml-2 text-cyan-500 font-medium">View Details</span>
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Remaining Stocks Grid */}
      <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
        {stocks.slice(3).map((stock, index) => (
          <div
            key={stock.stock_id}
            onClick={() => handleStockClick(stock.stock_id)}
            className="group cursor-pointer"
          >
            <div className="bg-white rounded-xl shadow-lg hover:shadow-xl transition-all duration-300 overflow-hidden border border-gray-100 transform hover:-translate-y-1">
              {/* Header */}
              <div className="bg-gradient-to-r from-gray-50 to-blue-50 p-4 border-b border-gray-100">
                <div className="flex items-center justify-between">
                  <div className="flex items-center space-x-3">
                    <div className="w-8 h-8 bg-blue-100 rounded-full flex items-center justify-center">
                      <span className="text-sm font-bold text-blue-600">#{index + 4}</span>
                    </div>
                    <span className="text-2xl">{getRankIcon(index + 3)}</span>
                  </div>
                  <div className="opacity-0 group-hover:opacity-100 transition-opacity duration-200">
                    <ExternalLink className="w-4 h-4 text-gray-400" />
                  </div>
                </div>
              </div>

              {/* Content */}
              <div className="p-6">
                <h3 className="text-xl font-bold text-gray-900 mb-1 group-hover:text-cyan-600 transition-colors duration-200">
                  {stock.stock_name}
                </h3>
                <p className="text-gray-600 mb-4 font-medium">ID: {stock.stock_id}</p>

                <div className="space-y-3">
                  <div className="flex justify-between items-center">
                    <span className="text-sm text-gray-600">Price:</span>
                    <span className="font-bold text-green-600">{stock.stock_price}</span>
                  </div>

                  <div className="flex justify-between items-center">
                    <span className="text-sm text-gray-600">Change:</span>
                    <span className={`font-semibold ${stock.price_change?.startsWith('+') ? 'text-green-600' : stock.price_change?.startsWith('-') ? 'text-red-600' : 'text-blue-600'}`}>{stock.price_change}</span>
                  </div>

                  <div className="flex justify-between items-center">
                    <span className="text-sm text-gray-600">Volume:</span>
                    <span className="font-semibold text-purple-600">{stock.volume}</span>
                  </div>

                  <div className="flex justify-between items-center">
                    <span className="text-sm text-gray-600">Rank:</span>
                    <span className="font-semibold text-orange-600">#{stock.rank}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

    </div>
  )
}

export default Top12