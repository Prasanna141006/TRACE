export interface ApiInfo {
  service: string
  name: string
  version: string
}

export interface HealthResponse {
  status: 'ok'
}

export interface ReadinessResponse {
  status: 'ready'
}

export interface ApiErrorResponse {
  error?: { message?: string }
}
