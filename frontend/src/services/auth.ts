import axios from 'axios'

// Create axios instance for auth API
const authApi = axios.create({
  baseURL: '/api/auth',
  timeout: 10000,
})

// Request interceptor to add auth token
authApi.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('auth_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// Response interceptor to handle token refresh
authApi.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (error.response?.status === 401 && error.config && !error.config._retry) {
      error.config._retry = true
      
      try {
        const refreshToken = localStorage.getItem('refresh_token')
        if (refreshToken) {
          const response = await authApi.post('/refresh', {
            refresh_token: refreshToken
          })
          
          const newToken = response.data.access_token
          localStorage.setItem('auth_token', newToken)
          
          // Retry the original request with new token
          error.config.headers.Authorization = `Bearer ${newToken}`
          return authApi.request(error.config)
        }
      } catch (refreshError) {
        // Refresh failed, logout user
        localStorage.removeItem('auth_token')
        localStorage.removeItem('refresh_token')
        localStorage.removeItem('user_data')
        window.location.href = '/login'
      }
    }
    
    return Promise.reject(error)
  }
)

// Types
export interface User {
  id: string
  username: string
  email: string
  first_name?: string
  last_name?: string
  role: string
  email_verified: boolean
  created_at: string
  last_login?: string
}

export interface AuthTokens {
  access_token: string
  refresh_token: string
  session_token: string
  expires_at: string
}

export interface LoginResponse {
  message: string
  user: User
  tokens: AuthTokens
}

export interface RegisterRequest {
  username: string
  email: string
  password: string
  first_name?: string
  last_name?: string
}

export interface RegisterResponse {
  message: string
  user_id: string
  verification_link?: string
}

// Authentication API methods
export const authApiMethods = {
  // Login
  login: async (username: string, password: string): Promise<LoginResponse> => {
    const response = await authApi.post('/login', {
      username,
      password
    })
    return response.data
  },

  // Register
  register: async (userData: RegisterRequest): Promise<RegisterResponse> => {
    const response = await authApi.post('/register', userData)
    return response.data
  },

  // Logout
  logout: async (): Promise<void> => {
    try {
      const sessionToken = localStorage.getItem('session_token')
      await authApi.post('/logout', {}, {
        headers: sessionToken ? { 'X-Session-Token': sessionToken } : {}
      })
    } finally {
      // Clear local storage regardless of API response
      localStorage.removeItem('auth_token')
      localStorage.removeItem('refresh_token')
      localStorage.removeItem('session_token')
      localStorage.removeItem('user_data')
    }
  },

  // Get current user
  getCurrentUser: async (): Promise<User> => {
    const response = await authApi.get('/me')
    return response.data.user
  },

  // Update profile
  updateProfile: async (userData: Partial<User>): Promise<User> => {
    const response = await authApi.put('/update-profile', userData)
    return response.data.user
  },

  // Verify email
  verifyEmail: async (token: string): Promise<{ message: string }> => {
    const response = await authApi.post('/verify-email', { token })
    return response.data
  },

  // Request password reset
  requestPasswordReset: async (email: string): Promise<{ message: string }> => {
    const response = await authApi.post('/request-password-reset', { email })
    return response.data
  },

  // Reset password
  resetPassword: async (token: string, password: string): Promise<{ message: string }> => {
    const response = await authApi.post('/reset-password', { token, password })
    return response.data
  },

  // Refresh token
  refreshToken: async (): Promise<{ access_token: string }> => {
    const refreshToken = localStorage.getItem('refresh_token')
    if (!refreshToken) {
      throw new Error('No refresh token available')
    }
    
    const response = await authApi.post('/refresh', {
      refresh_token: refreshToken
    })
    return response.data
  }
}

// Authentication utilities
export const authUtils = {
  // Check if user is authenticated
  isAuthenticated: (): boolean => {
    const token = localStorage.getItem('auth_token')
    const userData = localStorage.getItem('user_data')
    return !!(token && userData)
  },

  // Get current user from localStorage
  getCurrentUser: (): User | null => {
    const userData = localStorage.getItem('user_data')
    if (userData) {
      try {
        return JSON.parse(userData)
      } catch {
        return null
      }
    }
    return null
  },

  // Get auth token
  getToken: (): string | null => {
    return localStorage.getItem('auth_token')
  },

  // Check if user has specific role
  hasRole: (role: string): boolean => {
    const user = authUtils.getCurrentUser()
    return user?.role === role
  },

  // Check if user is admin
  isAdmin: (): boolean => {
    return authUtils.hasRole('admin')
  },

  // Logout user
  logout: async (): Promise<void> => {
    await authApiMethods.logout()
    // Redirect will be handled by the API response interceptor
  }
}

// Export the configured axios instance and auth methods
export { authApiMethods as authApi }