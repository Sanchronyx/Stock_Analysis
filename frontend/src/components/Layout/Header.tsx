import { Link, useNavigate } from 'react-router-dom'
import { Home, LogOut, User, History as HistoryIcon } from 'lucide-react'
import { useState, useRef, useEffect } from 'react'
import SearchBar from './SearchBar'
import { authUtils } from '../../services/auth'

const Header = () => {
  const navigate = useNavigate()
  const currentUser = authUtils.getCurrentUser()
  const [isDropdownOpen, setIsDropdownOpen] = useState(false)
  const dropdownRef = useRef<HTMLDivElement>(null)

  const handleLogout = async () => {
    try {
      await authUtils.logout()
      navigate('/login')
    } catch (error) {
      // Even if logout fails, clear local storage and redirect
      localStorage.clear()
      navigate('/login')
    }
  }

  // Close dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsDropdownOpen(false)
      }
    }

    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  return (
    <header className="bg-gradient-to-r from-cyan-400 to-blue-500 shadow-xl">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-20">
          {/* Logo and Title */}
          <Link 
            to="/" 
            className="flex items-center space-x-3 text-white hover:text-white/90 transition-colors duration-200"
          >
            <Home className="w-8 h-8" />
            <span className="text-2xl font-bold tracking-tight">
              STOCK ANALYSIS PROJECT
            </span>
          </Link>

          {/* Search Bar */}
          <div className="flex-1 max-w-2xl mx-8">
            <SearchBar />
          </div>

          {/* Navigation Links */}
          <nav className="hidden md:flex items-center space-x-6">
            <Link 
              to="/top12" 
              className="text-white/90 hover:text-white font-medium transition-colors duration-200"
            >
              Top 12
            </Link>
            <Link 
              to="/stock-list" 
              className="text-white/90 hover:text-white font-medium transition-colors duration-200"
            >
              Stock List
            </Link>
            <Link 
              to="/calculator" 
              className="text-white/90 hover:text-white font-medium transition-colors duration-200"
            >
              Calculator
            </Link>
            
            {/* User Menu */}
            <div className="flex items-center space-x-4 ml-6 pl-6 border-l border-white/20">
              <div className="relative" ref={dropdownRef}>
                <button
                  onClick={() => setIsDropdownOpen(!isDropdownOpen)}
                  className="flex items-center space-x-2 text-white/90 hover:text-white font-medium transition-colors duration-200"
                >
                  <User className="w-5 h-5" />
                  <span className="font-medium">
                    {currentUser?.username || 'User'}
                  </span>
                </button>

                {/* Dropdown Menu */}
                {isDropdownOpen && (
                  <div className="absolute right-0 mt-2 w-48 bg-white rounded-lg shadow-lg py-2 z-50">
                    <Link
                      to="/history"
                      onClick={() => setIsDropdownOpen(false)}
                      className="flex items-center space-x-2 px-4 py-2 text-gray-700 hover:bg-gray-100 transition-colors duration-200"
                    >
                      <HistoryIcon className="w-4 h-4" />
                      <span>View History</span>
                    </Link>
                  </div>
                )}
              </div>
              <button
                onClick={handleLogout}
                className="flex items-center space-x-2 text-white/90 hover:text-white font-medium transition-colors duration-200 bg-white/10 hover:bg-white/20 px-3 py-2 rounded-lg"
              >
                <LogOut className="w-4 h-4" />
                <span>Logout</span>
              </button>
            </div>
          </nav>
        </div>
      </div>
    </header>
  )
}

export default Header