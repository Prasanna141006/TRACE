export type ReportKind = 'lost' | 'found'
export type ReportStatus = 'open' | 'resolved'

export interface ReportLocation {
  station_id: string
  level: string
  zone: string
}

export interface ReportInput {
  kind: ReportKind
  title: string
  category: string
  description: string
  colour: string
  brand: string
  distinctive_features: string
  notes: string
  occurred_at: string
  location: ReportLocation
}

export interface ReportSummary extends Pick<ReportInput, 'kind' | 'title' | 'category' | 'location'> {
  id: string
  created_at: string
  status: ReportStatus
  has_photo: boolean
}

export interface ReportDetail extends ReportSummary, ReportInput {
  updated_at: string
}

export interface ReportPage {
  items: ReportSummary[]
  next_cursor: string | null
}

export interface ReportingOption {
  id: string
  label: string
}

export interface ReportingOptions {
  station: ReportingOption
  levels: (ReportingOption & { zones: ReportingOption[] })[]
  categories: ReportingOption[]
  photo_upload_enabled: boolean
  max_photo_bytes: number
}
