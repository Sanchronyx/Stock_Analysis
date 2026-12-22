import { useState } from 'react'
import { Calculator as CalculatorIcon, DollarSign, TrendingUp, Percent } from 'lucide-react'
import { stockApi } from '../services/api'
import { CalculatorResult } from '../types/stock'

const Calculator = () => {
  const [formData, setFormData] = useState({
    stockPrice: '',
    shares: '',
    yield: '',
  })
  const [result, setResult] = useState<CalculatorResult | null>(null)
  const [error, setError] = useState<string>('')
  const [isLoading, setIsLoading] = useState(false)

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { name, value } = e.target
    setFormData(prev => ({
      ...prev,
      [name]: value
    }))
    setError('')
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setIsLoading(true)

    try {
      const stockPrice = parseFloat(formData.stockPrice)
      const shares = parseInt(formData.shares)
      const yieldRate = parseFloat(formData.yield)

      if (isNaN(stockPrice) || isNaN(shares) || isNaN(yieldRate)) {
        throw new Error('Please enter valid numbers for all fields')
      }

      if (stockPrice <= 0 || shares <= 0 || yieldRate < 0) {
        throw new Error('Please enter positive values')
      }

      const calculationResult = await stockApi.calculateDividend(stockPrice, shares, yieldRate)
      setResult(calculationResult)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Calculation failed')
      setResult(null)
    } finally {
      setIsLoading(false)
    }
  }

  const resetForm = () => {
    setFormData({ stockPrice: '', shares: '', yield: '' })
    setResult(null)
    setError('')
  }

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8">
      {/* Header */}
      <div className="text-center mb-12">
        <div className="flex justify-center mb-6">
          <div className="w-20 h-20 bg-gradient-to-br from-purple-400 to-purple-600 rounded-full flex items-center justify-center">
            <CalculatorIcon className="w-10 h-10 text-white" />
          </div>
        </div>
        <h1 className="text-4xl font-bold text-gray-900 mb-4">💰 Dividend Calculator</h1>
        <p className="text-xl text-gray-600 max-w-2xl mx-auto">
          Calculate your potential dividend returns based on stock price, number of shares, and dividend yield.
        </p>
      </div>

      <div className="grid lg:grid-cols-2 gap-12">
        {/* Calculator Form */}
        <div className="bg-white rounded-2xl shadow-xl p-8">
          <h2 className="text-2xl font-semibold text-gray-900 mb-6">Investment Details</h2>
          
          <form onSubmit={handleSubmit} className="space-y-6">
            {/* Stock Price */}
            <div>
              <label htmlFor="stockPrice" className="block text-sm font-medium text-gray-700 mb-2">
                <DollarSign className="w-4 h-4 inline mr-2" />
                Stock Price (per share)
              </label>
              <input
                type="number"
                id="stockPrice"
                name="stockPrice"
                value={formData.stockPrice}
                onChange={handleInputChange}
                step="0.01"
                min="0.01"
                required
                className="input-field"
                placeholder="e.g., 150.25"
              />
            </div>

            {/* Number of Shares */}
            <div>
              <label htmlFor="shares" className="block text-sm font-medium text-gray-700 mb-2">
                <TrendingUp className="w-4 h-4 inline mr-2" />
                Number of Shares
              </label>
              <input
                type="number"
                id="shares"
                name="shares"
                value={formData.shares}
                onChange={handleInputChange}
                min="1"
                required
                className="input-field"
                placeholder="e.g., 100"
              />
            </div>

            {/* Dividend Yield */}
            <div>
              <label htmlFor="yield" className="block text-sm font-medium text-gray-700 mb-2">
                <Percent className="w-4 h-4 inline mr-2" />
                Average Dividend Yield (%)
              </label>
              <input
                type="number"
                id="yield"
                name="yield"
                value={formData.yield}
                onChange={handleInputChange}
                step="0.01"
                min="0"
                required
                className="input-field"
                placeholder="e.g., 3.5"
              />
            </div>

            {/* Error Message */}
            {error && (
              <div className="bg-red-50 border border-red-200 rounded-lg p-4">
                <p className="text-red-700 text-sm">{error}</p>
              </div>
            )}

            {/* Buttons */}
            <div className="flex space-x-4">
              <button
                type="submit"
                disabled={isLoading}
                className="flex-1 btn-primary disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {isLoading ? (
                  <div className="flex items-center justify-center">
                    <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin mr-2"></div>
                    Calculating...
                  </div>
                ) : (
                  'Calculate Dividend'
                )}
              </button>
              <button
                type="button"
                onClick={resetForm}
                className="btn-secondary"
              >
                Reset
              </button>
            </div>
          </form>
        </div>

        {/* Results Panel */}
        <div className="bg-white rounded-2xl shadow-xl p-8">
          <h2 className="text-2xl font-semibold text-gray-900 mb-6">Calculation Results</h2>
          
          {result ? (
            <div className="space-y-6">
              <div className="bg-gradient-to-r from-green-50 to-green-100 rounded-xl p-6 border border-green-200">
                <h3 className="text-lg font-semibold text-green-800 mb-4">Your Dividend Returns</h3>
                
                <div className="space-y-4">
                  <div className="flex justify-between items-center">
                    <span className="text-green-700">Dividend per Share:</span>
                    <span className="text-2xl font-bold text-green-800">
                      ${result.dividend_per_share.toFixed(2)}
                    </span>
                  </div>
                  
                  <div className="border-t border-green-200 pt-4">
                    <div className="flex justify-between items-center">
                      <span className="text-green-700 font-medium">Total Annual Dividend:</span>
                      <span className="text-3xl font-bold text-green-800">
                        ${result.total_dividend.toFixed(2)}
                      </span>
                    </div>
                  </div>
                </div>
              </div>

              {/* Additional Info */}
              <div className="bg-blue-50 rounded-xl p-6 border border-blue-200">
                <h4 className="font-semibold text-blue-800 mb-3">Investment Summary</h4>
                <div className="space-y-2 text-sm text-blue-700">
                  <div className="flex justify-between">
                    <span>Total Investment:</span>
                    <span>${(parseFloat(formData.stockPrice) * parseInt(formData.shares)).toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Annual Yield:</span>
                    <span>{formData.yield}%</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Monthly Dividend (est):</span>
                    <span>${(result.total_dividend / 12).toFixed(2)}</span>
                  </div>
                </div>
              </div>
            </div>
          ) : (
            <div className="text-center py-12">
              <div className="w-24 h-24 bg-gray-100 rounded-full flex items-center justify-center mx-auto mb-4">
                <CalculatorIcon className="w-12 h-12 text-gray-400" />
              </div>
              <p className="text-gray-500">Enter your investment details to calculate potential dividend returns</p>
            </div>
          )}
        </div>
      </div>

    </div>
  )
}

export default Calculator