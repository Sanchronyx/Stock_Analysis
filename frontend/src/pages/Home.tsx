import { Link } from 'react-router-dom'
import { TrendingUp, List, Calculator } from 'lucide-react'

const Home = () => {
  const features = [
    {
      to: '/top12',
      icon: TrendingUp,
      title: 'Top 12 Stocks',
      description: 'Discover the most actively traded stocks based on trading volume',
      gradient: 'from-green-400 to-green-600',
      emoji: '📈'
    },
    {
      to: '/stock-list',
      icon: List,
      title: 'Stock List',
      description: 'Browse and analyze comprehensive stock data with advanced filtering',
      gradient: 'from-blue-400 to-blue-600',
      emoji: '📊'
    },
    {
      to: '/calculator',
      icon: Calculator,
      title: 'Dividend Calculator',
      description: 'Calculate potential dividend returns on your investments',
      gradient: 'from-purple-400 to-purple-600',
      emoji: '🧮'
    }
  ]

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
      {/* Hero Section */}
      <div className="text-center mb-16">
        <h1 className="text-5xl md:text-6xl font-bold text-gray-900 mb-6">
          Explore Stock Analysis
        </h1>
        <p className="text-xl text-gray-600 max-w-3xl mx-auto">
          Comprehensive stock analysis tools to help you make informed investment decisions. 
          Analyze performance, calculate dividends, and discover top-performing stocks.
        </p>
      </div>

      {/* Feature Cards */}
      <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-8 mb-16">
        {features.map((feature) => {
          const IconComponent = feature.icon
          return (
            <Link
              key={feature.to}
              to={feature.to}
              className="group block"
            >
              <div className="relative h-80 bg-white rounded-2xl shadow-lg hover:shadow-2xl transition-all duration-300 transform hover:-translate-y-2 overflow-hidden">
                {/* Gradient Background */}
                <div className={`absolute inset-0 bg-gradient-to-br ${feature.gradient} opacity-0 group-hover:opacity-10 transition-opacity duration-300`} />
                
                {/* Content */}
                <div className="relative h-full flex flex-col items-center justify-center p-8 text-center">
                  {/* Emoji */}
                  <div className="text-6xl mb-4 transform group-hover:scale-110 transition-transform duration-300">
                    {feature.emoji}
                  </div>
                  
                  {/* Icon */}
                  <div className={`w-16 h-16 rounded-full bg-gradient-to-br ${feature.gradient} flex items-center justify-center mb-6 transform group-hover:scale-110 transition-transform duration-300`}>
                    <IconComponent className="w-8 h-8 text-white" />
                  </div>
                  
                  {/* Title */}
                  <h3 className="text-2xl font-bold text-gray-900 mb-4 group-hover:text-gray-800 transition-colors duration-300">
                    {feature.title}
                  </h3>
                  
                  {/* Description */}
                  <p className="text-gray-600 leading-relaxed group-hover:text-gray-700 transition-colors duration-300">
                    {feature.description}
                  </p>
                  
                  {/* Arrow indicator */}
                  <div className="absolute bottom-6 right-6 w-8 h-8 bg-gray-100 rounded-full flex items-center justify-center opacity-0 group-hover:opacity-100 transform translate-x-2 group-hover:translate-x-0 transition-all duration-300">
                    <svg className="w-4 h-4 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                    </svg>
                  </div>
                </div>
              </div>
            </Link>
          )
        })}
      </div>

    </div>
  )
}

export default Home