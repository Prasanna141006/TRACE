import { getApps, initializeApp } from 'firebase/app'
import { connectAuthEmulator, getAuth } from 'firebase/auth'
import { connectFirestoreEmulator, getFirestore } from 'firebase/firestore/lite'

const env = import.meta.env
const config = {
  apiKey: env.VITE_FIREBASE_API_KEY,
  authDomain: env.VITE_FIREBASE_AUTH_DOMAIN,
  projectId: env.VITE_FIREBASE_PROJECT_ID,
  appId: env.VITE_FIREBASE_APP_ID,
  storageBucket: env.VITE_FIREBASE_STORAGE_BUCKET || undefined,
  messagingSenderId: env.VITE_FIREBASE_MESSAGING_SENDER_ID || undefined,
  measurementId: env.VITE_FIREBASE_MEASUREMENT_ID || undefined,
}

function initializeFirebase() {
  if (!config.apiKey || !config.authDomain || !config.projectId || !config.appId) return null

  const authEmulator = env.DEV ? env.VITE_FIREBASE_AUTH_EMULATOR_URL : undefined
  const firestoreEmulatorPort = env.DEV ? env.VITE_FIRESTORE_EMULATOR_PORT : undefined
  let authEmulatorOrigin: string | undefined
  if (authEmulator || firestoreEmulatorPort) {
    if (!config.projectId.startsWith('demo-')) throw new Error('Emulators require a demo project ID.')
    if (authEmulator) {
      const url = new URL(authEmulator)
      if (url.origin !== url.href.replace(/\/$/, '') || url.protocol !== 'http:' || url.hostname !== '127.0.0.1') {
        throw new Error('The Auth emulator URL must be a local HTTP origin.')
      }
      authEmulatorOrigin = url.origin
    }
  }

  const app = getApps().find(({ name }) => name === 'trace-web') ?? initializeApp(config, 'trace-web')
  const auth = getAuth(app)
  if (authEmulatorOrigin && !auth.emulatorConfig) connectAuthEmulator(auth, authEmulatorOrigin)
  const db = getFirestore(app)
  if (firestoreEmulatorPort) connectFirestoreEmulator(db, '127.0.0.1', Number(firestoreEmulatorPort))
  return { auth, db }
}

let firebase: ReturnType<typeof initializeFirebase> | undefined

export function getFirebase() {
  firebase ??= initializeFirebase()
  return firebase
}
