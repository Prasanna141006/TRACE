import { onAuthStateChanged } from 'firebase/auth'
import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { AuthContext } from '../hooks/useAuth'
import type { AuthState } from '../hooks/useAuth'
import { getFirebase } from '../services/firebase'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: 'loading' })

  useEffect(() => {
    try {
      const firebase = getFirebase()
      if (!firebase) {
        setState({ status: 'unavailable', message: 'Firebase sign-in hasn’t been configured for this app.' })
        return
      }
      return onAuthStateChanged(firebase.auth, (user) => {
        setState({ status: 'ready', auth: firebase.auth, user })
      })
    } catch {
      setState({ status: 'unavailable', message: 'Sign-in could not start. Check the Firebase configuration and reload.' })
    }
  }, [])

  return <AuthContext.Provider value={state}>{children}</AuthContext.Provider>
}
