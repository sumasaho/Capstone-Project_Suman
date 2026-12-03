import { createContext, useCallback, useContext, useMemo, useState } from 'react'
import type { PropsWithChildren } from 'react'
import { authenticate, createAuthorizedClient } from './api'
import type { AuthorizedClient } from './api'
import type { AuthSession } from './types'

interface AuthState {
  session: AuthSession | null
  notice: string
}

interface AuthContextValue extends AuthState {
  client: AuthorizedClient | null
  signIn: (username: string, password: string, signal: AbortSignal) => Promise<void>
  signOut: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: PropsWithChildren) {
  const [state, setState] = useState<AuthState>({ session: null, notice: '' })
  const token = state.session?.token

  const signIn = useCallback(async (username: string, password: string, signal: AbortSignal) => {
    const session = await authenticate(username, password, signal)
    if (!signal.aborted) setState({ session, notice: '' })
  }, [])

  const signOut = useCallback(() => {
    setState({ session: null, notice: '' })
  }, [])

  const client = useMemo(() => {
    if (!token) return null
    return createAuthorizedClient(token, () => {
      setState((current) => current.session?.token === token
        ? { session: null, notice: 'Your session has ended. Sign in again.' }
        : current)
    })
  }, [token])

  return (
    <AuthContext.Provider value={{ ...state, client, signIn, signOut }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const value = useContext(AuthContext)
  if (!value) throw new Error('AuthProvider is required')
  return value
}
