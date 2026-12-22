import { Routes, Route } from 'react-router-dom'
import Layout from './components/Layout/Layout'
import AuthGuard from './components/Auth/AuthGuard'
import Home from './pages/Home'
import Calculator from './pages/Calculator'
import StockList from './pages/StockList'
import Top12 from './pages/Top12'
import StockDetail from './pages/StockDetail'
import HistoryPage from './pages/History'
import Login from './pages/Login'
import Register from './pages/Register'

function App() {
  return (
    <Routes>
      {/* Public routes without layout */}
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      
      {/* Protected routes with layout */}
      <Route path="/*" element={
        <AuthGuard>
          <Layout>
            <Routes>
              <Route path="/" element={<Home />} />
              <Route path="/calculator" element={<Calculator />} />
              <Route path="/stock-list" element={<StockList />} />
              <Route path="/top12" element={<Top12 />} />
              <Route path="/stock/:stockId" element={<StockDetail />} />
              <Route path="/history" element={<HistoryPage />} />
            </Routes>
          </Layout>
        </AuthGuard>
      } />
    </Routes>
  )
}

export default App