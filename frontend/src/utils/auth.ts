import { FirebaseError } from 'firebase/app'

export function authErrorMessage(error: unknown, fallback: string) {
  if (!(error instanceof FirebaseError)) return fallback

  switch (error.code) {
    case 'auth/invalid-credential':
    case 'auth/wrong-password':
    case 'auth/user-not-found':
      return 'The email or password is incorrect.'
    case 'auth/email-already-in-use':
      return 'An account could not be created. If you already registered, sign in.'
    case 'auth/invalid-email':
      return 'Enter a valid email address.'
    case 'auth/weak-password':
    case 'auth/password-does-not-meet-requirements':
      return 'Choose a password that meets the account password requirements.'
    case 'auth/invalid-phone-number':
      return 'Enter a valid number with its country code, for example +919876543210.'
    case 'auth/invalid-verification-code':
      return 'That code is incorrect. Check the SMS and try again.'
    case 'auth/code-expired':
    case 'auth/session-expired':
      return 'This code has expired. Request a new code.'
    case 'auth/too-many-requests':
    case 'auth/quota-exceeded':
      return 'Too many verification attempts. Wait a while and try again.'
    case 'auth/network-request-failed':
      return 'The sign-in service could not be reached. Check your connection and retry.'
    case 'auth/captcha-check-failed':
      return 'Verification could not be completed. Try the reCAPTCHA again.'
    case 'auth/operation-not-allowed':
    case 'auth/unauthorized-domain':
    case 'auth/app-not-authorized':
    case 'auth/billing-not-enabled':
    case 'auth/invalid-app-credential':
      return 'This sign-in method is unavailable here. Try another method.'
    default:
      return fallback
  }
}
