import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { auth, googleProvider, signInWithPopup, firebaseSignOut, onAuthStateChanged, type User } from '@/lib/firebase'

interface AuthContextValue {
  user: User | null
  idToken: string | null
  loading: boolean
  signInWithGoogle: () => Promise<void>
  signOut: () => Promise<void>
  setDemoUser: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

const DEMO_USER = { email: 'dr_smith@hospital.org', displayName: 'Dr. Smith', photoURL: null, uid: 'demo-user' } as unknown as User
const DEMO_TOKEN = 'demo-token'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [idToken, setIdToken] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!auth) {
      setLoading(false)
      return
    }
    const unsub = onAuthStateChanged(auth, async (u) => {
      setUser(u)
      if (u) {
        const token = await u.getIdToken()
        setIdToken(token)
      } else {
        setIdToken(null)
      }
      setLoading(false)
    })
    return unsub
  }, [])

  const signInWithGoogle = async () => {
    if (!auth) throw new Error('Firebase not configured')
    await signInWithPopup(auth, googleProvider)
  }

  const signOut = async () => {
    if (auth) await firebaseSignOut(auth)
    setUser(null)
    setIdToken(null)
  }

  const setDemoUser = () => {
    setUser(DEMO_USER)
    setIdToken(DEMO_TOKEN)
    setLoading(false)
  }

  return (
    <AuthContext.Provider value={{ user, idToken, loading, signInWithGoogle, signOut, setDemoUser }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
