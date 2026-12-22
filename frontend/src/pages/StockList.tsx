import { useState, useEffect } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { ArrowUpDown, ArrowUp, ArrowDown, List } from 'lucide-react'
import { stockApi } from '../services/api'
import { Stock } from '../types/stock'
import Pagination from '../components/common/Pagination'

interface StockListData {
  stocks: Stock[];
  page: number;
  totalPages: number;
  start: number;
}

const StockList = () => {
  const [searchParams, setSearchParams] = useSearchParams()
  const navigate = useNavigate()
  
  const [data, setData] = useState<StockListData | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string>('')

  const currentPage = parseInt(searchParams.get('page') || '1')
  const sortBy = searchParams.get('sort_by') || 'Rank'
  const order = searchParams.get('order') as 'asc' | 'desc' || 'asc'

  const columns = [
    { key: 'rank', label: 'Rank', sortable: false },
    { key: 'stock_id', label: 'Stock ID', sortable: true },
    { key: 'stock_name', label: 'Name', sortable: true },
    { key: 'stock_price', label: 'Price', sortable: true },
    { key: 'price_change', label: 'Change', sortable: true },
    { key: 'volume', label: 'Volume', sortable: true },
  ]

  useEffect(() => {
    fetchStockList()
  }, [currentPage, sortBy, order])

  const fetchStockList = async () => {
    setIsLoading(true)
    setError('')
    
    try {
      const result = await stockApi.getStockList(currentPage, sortBy, order)
      setData(result)
    } catch (err) {
      setError('Failed to load stock list. Please try again.')
      console.error('Error fetching stock list:', err)
    } finally {
      setIsLoading(false)
    }
  }

  const handleSort = (columnKey: string) => {
    if (!columns.find(col => col.key === columnKey)?.sortable) return

    const newOrder = sortBy === columnKey && order === 'asc' ? 'desc' : 'asc'
    const newParams = new URLSearchParams(searchParams)
    newParams.set('sort_by', columnKey)
    newParams.set('order', newOrder)
    newParams.set('page', '1') // Reset to first page when sorting
    setSearchParams(newParams)
  }

  const handlePageChange = (page: number) => {
    const newParams = new URLSearchParams(searchParams)
    newParams.set('page', page.toString())
    setSearchParams(newParams)
  }

  const handleRowClick = (stockId: string) => {
    navigate(`/stock/${stockId}`)
  }

  const getSortIcon = (columnKey: string) => {
    if (sortBy !== columnKey) return <ArrowUpDown className="w-4 h-4 text-gray-400" />
    return order === 'asc' ? 
      <ArrowUp className="w-4 h-4 text-cyan-500" /> : 
      <ArrowDown className="w-4 h-4 text-cyan-500" />
  }

  if (isLoading) {
    return (
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-center py-20">
          <div className="text-center">
            <div className="w-16 h-16 border-4 border-cyan-400 border-t-transparent rounded-full animate-spin mx-auto mb-4"></div>
            <p className="text-gray-600">Loading stock data...</p>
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
            onClick={fetchStockList}
            className="mt-4 btn-primary"
          >
            Try Again
          </button>
        </div>
      </div>
    )
  }

  if (!data) return null

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
      {/* Header */}
      <div className="text-center mb-8">
        <div className="flex justify-center mb-4">
          <div className="w-16 h-16 bg-gradient-to-br from-blue-400 to-blue-600 rounded-full flex items-center justify-center">
            <List className="w-8 h-8 text-white" />
          </div>
        </div>
        <h1 className="text-4xl font-bold text-gray-900 mb-4">📊 Stock List</h1>
        <p className="text-xl text-gray-600">
          Browse and analyze comprehensive stock data with sortable columns and detailed information
        </p>
      </div>

      {/* Table Container */}
      <div className="bg-white rounded-2xl shadow-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200">
            {/* Table Header */}
            <thead className="bg-gradient-to-r from-cyan-400 to-blue-500">
              <tr>
                {columns.map((column) => (
                  <th
                    key={column.key}
                    className={`px-6 py-4 text-left text-sm font-semibold text-white uppercase tracking-wider ${
                      column.sortable ? 'cursor-pointer hover:bg-white/10 transition-colors duration-150' : ''
                    }`}
                    onClick={() => column.sortable && handleSort(column.key)}
                  >
                    <div className="flex items-center space-x-2">
                      <span>{column.label}</span>
                      {column.sortable && getSortIcon(column.key)}
                    </div>
                  </th>
                ))}
              </tr>
            </thead>

            {/* Table Body */}
            <tbody className="bg-white divide-y divide-gray-100">
              {data.stocks.map((stock, index) => (
                <tr
                  key={stock.stock_id}
                  onClick={() => handleRowClick(stock.stock_id)}
                  className="hover:bg-gray-50 cursor-pointer transition-colors duration-150"
                >
                  <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">
                    #{data.start + index}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm font-bold text-cyan-600">
                    {stock.stock_id}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                    {stock.stock_name}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900 font-medium">
                    {stock.stock_price}
                  </td>
                  <td className={`px-6 py-4 whitespace-nowrap text-sm font-medium ${
                    stock.price_change.startsWith('+') ? 'text-green-600' :
                    stock.price_change.startsWith('-') ? 'text-red-600' : 'text-gray-900'
                  }`}>
                    {stock.price_change}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                    {stock.volume}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="bg-gray-50 px-6 py-4">
          <Pagination
            currentPage={data.page}
            totalPages={data.totalPages}
            onPageChange={handlePageChange}
          />
        </div>
      </div>

      {/* Summary Stats */}
      <div className="mt-8 grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-white rounded-xl shadow-lg p-6 text-center">
          <div className="text-3xl font-bold text-cyan-500 mb-2">
            {data.stocks.length}
          </div>
          <div className="text-gray-600">Stocks on This Page</div>
        </div>
        <div className="bg-white rounded-xl shadow-lg p-6 text-center">
          <div className="text-3xl font-bold text-blue-500 mb-2">
            {data.totalPages}
          </div>
          <div className="text-gray-600">Total Pages</div>
        </div>
        <div className="bg-white rounded-xl shadow-lg p-6 text-center">
          <div className="text-3xl font-bold text-green-500 mb-2">
            {data.page}
          </div>
          <div className="text-gray-600">Current Page</div>
        </div>
      </div>
    </div>
  )
}

export default StockList