import { ReactNode } from 'react'
import Header from './Header'

interface LayoutProps {
  children: ReactNode;
}

const Layout = ({ children }: LayoutProps) => {
  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 to-blue-50">
      <Header />
      <main className="py-8">
        {children}
      </main>
    </div>
  )
}

export default Layout