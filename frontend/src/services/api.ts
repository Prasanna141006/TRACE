import type { ApiErrorResponse, ApiInfo, HealthResponse, ReadinessResponse } from '../types/api'
import type { MatchAnalysisResult, MatchView } from '../types/matching'
import type { ReportDetail, ReportInput, ReportPage, ReportStatus, ReportingOptions } from '../types/reporting'

const apiOrigin = (import.meta.env.VITE_API_ORIGIN ?? '').replace(/\/+$/, '')

function apiError(status: number, payload: ApiErrorResponse | null) {
  const message = payload?.error?.message
  return new Error(typeof message === 'string' ? message : `Service request failed (${status}).`)
}

async function request(
  path: string, signal: AbortSignal, token?: string, options: RequestInit = {}, timeoutMs = 20_000,
) {
  const headers = new Headers(options.headers)
  if (!headers.has('Accept')) headers.set('Accept', 'application/json')
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const deadline = AbortSignal.any([signal, AbortSignal.timeout(timeoutMs)])
  const response = await fetch(`${apiOrigin}${path}`, {
    ...options, headers, cache: 'no-store', signal: deadline,
  }).catch((error: unknown) => {
    if (!signal.aborted && deadline.aborted) throw new Error('TRACE did not respond in time. Try again.')
    throw error
  })

  if (!response.ok) {
    const payload: ApiErrorResponse | null = await response.json().catch(() => null)
    throw apiError(response.status, payload)
  }
  return response
}

async function getJson<T>(path: string, signal: AbortSignal, token?: string, options?: RequestInit, timeoutMs?: number): Promise<T> {
  const response = await request(path, signal, token, options, timeoutMs)
  if (!response.headers.get('content-type')?.includes('application/json')) {
    throw new Error('The service returned an unexpected response.')
  }
  return response.json() as Promise<T>
}

const reportPath = (id: string) => `/api/reports/${encodeURIComponent(id)}`

export const api = {
  info: (signal: AbortSignal) => getJson<ApiInfo>('/api', signal),
  health: (signal: AbortSignal) => getJson<HealthResponse>('/health', signal),
  readiness: (signal: AbortSignal) => getJson<ReadinessResponse>('/ready', signal),
  me: (token: string, signal: AbortSignal) => getJson<{ uid: string }>('/api/me', signal, token),
  reportOptions: (token: string, signal: AbortSignal) =>
    getJson<ReportingOptions>('/api/report-options', signal, token),
  reports: (token: string, signal: AbortSignal, cursor?: string) =>
    getJson<ReportPage>(cursor ? `/api/reports?cursor=${encodeURIComponent(cursor)}` : '/api/reports', signal, token),
  report: (token: string, signal: AbortSignal, id: string) =>
    getJson<ReportDetail>(reportPath(id), signal, token),
  reportPhoto: async (token: string, signal: AbortSignal, id: string) =>
    (await request(`${reportPath(id)}/photo`, signal, token, { headers: { Accept: 'image/jpeg' } })).blob(),
  updateReportStatus: (token: string, signal: AbortSignal, id: string, status: ReportStatus) =>
    getJson<ReportDetail>(`${reportPath(id)}/status`, signal, token, {
      method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ status }),
    }),
  analyseMatches: (token: string, signal: AbortSignal, id: string) =>
    getJson<MatchAnalysisResult>(`/api/matches/analyse/${encodeURIComponent(id)}`, signal, token, { method: 'POST' }, 75_000),
  matches: (token: string, signal: AbortSignal, id?: string) =>
    getJson<MatchView[]>(id ? `/api/matches?report_id=${encodeURIComponent(id)}` : '/api/matches', signal, token),
  match: (token: string, signal: AbortSignal, id: string) =>
    getJson<MatchView>(`/api/matches/${encodeURIComponent(id)}`, signal, token),
}

export function submitReport(
  payload: ReportInput, photo: File | null, submissionId: string, token: string,
  signal: AbortSignal, onProgress: (percent: number) => void,
): Promise<ReportDetail> {
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(new DOMException('Upload cancelled.', 'AbortError'))
      return
    }

    const form = new FormData()
    form.set('report', JSON.stringify(payload))
    if (photo) form.set('photo', photo)

    const xhr = new XMLHttpRequest()
    const abort = () => xhr.abort()
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(Math.round(100 * event.loaded / event.total))
    }
    xhr.upload.onload = () => onProgress(100)
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300 && xhr.response?.id) {
        resolve(xhr.response as ReportDetail)
      } else {
        reject(apiError(xhr.status, xhr.response as ApiErrorResponse | null))
      }
    }
    xhr.onerror = () => reject(new Error('Could not reach TRACE. Try submitting again.'))
    xhr.ontimeout = () => reject(new Error('The report took too long to save. Try submitting again.'))
    xhr.onabort = () => reject(new DOMException('Upload cancelled.', 'AbortError'))
    xhr.onloadend = () => signal.removeEventListener('abort', abort)
    xhr.open('PUT', `${apiOrigin}/api/reports/submissions/${encodeURIComponent(submissionId)}`)
    xhr.responseType = 'json'
    xhr.timeout = 90_000
    xhr.setRequestHeader('Authorization', `Bearer ${token}`)
    xhr.setRequestHeader('Accept', 'application/json')
    signal.addEventListener('abort', abort, { once: true })
    xhr.send(form)
  })
}
