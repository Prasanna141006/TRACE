import type { User } from 'firebase/auth'

export function getRequestToken(user: User, signal: AbortSignal): Promise<string> {
  const deadline = AbortSignal.any([signal, AbortSignal.timeout(8_000)])
  return new Promise((resolve, reject) => {
    const cancel = () => reject(signal.aborted
      ? signal.reason
      : new Error('Checking your sign-in took too long. Try again.'))
    if (deadline.aborted) {
      cancel()
      return
    }
    deadline.addEventListener('abort', cancel, { once: true })
    void user.getIdToken().then(resolve, reject)
      .finally(() => deadline.removeEventListener('abort', cancel))
  })
}
