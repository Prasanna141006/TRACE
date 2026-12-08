import { createContext, useContext } from 'react'
import type { Auth, User } from 'firebase/auth'

export type AuthState =
  | { status: 'loading' }
  | { status: 'unavailable'; message: string }
  | { status: 'ready'; auth: Auth; user: User | null }

export const AuthContext = createContext<AuthState>({ status: 'loading' })

export function useAuth() {
  return useContext(AuthContext)
}
