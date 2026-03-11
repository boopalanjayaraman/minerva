import { initializeApp, type FirebaseApp } from 'firebase/app'
import { getAuth, GoogleAuthProvider, signInWithPopup, signOut as firebaseSignOut, onAuthStateChanged, type Auth, type User } from 'firebase/auth'

const apiKey = import.meta.env.VITE_FIREBASE_API_KEY

let app: FirebaseApp | null = null
let _auth: Auth | null = null

if (apiKey) {
  app = initializeApp({
    apiKey,
    authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
    projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
    appId: import.meta.env.VITE_FIREBASE_APP_ID,
  })
  _auth = getAuth(app)
}

export const auth = _auth
export const googleProvider = new GoogleAuthProvider()
export { signInWithPopup, firebaseSignOut, onAuthStateChanged, type User }
