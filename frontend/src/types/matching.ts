import type { ReportKind } from './reporting'

export interface ItemAnalysis {
  category: string | null
  subtype: string | null
  main_colour: string | null
  secondary_colours: string[]
  brand: string | null
  visible_text: string[]
  shape: string | null
  material: string | null
  approximate_size: string | null
  distinctive_features: string[]
  accessories: string[]
  markings: string[]
  uncertainty: string[]
  missing_information: string[]
}

export interface MatchView {
  id: string
  report_id: string
  candidate_report_id: string
  report_title: string
  score: number
  confidence: 'low' | 'medium' | 'high'
  visual_comparison: boolean
  explanation: string
  matching_attributes: string[]
  conflicting_attributes: string[]
  candidate: {
    kind: ReportKind
    category: string
    station_id: string
    level: string
    owned: boolean
  }
}

export interface MatchAnalysisResult {
  analysis: { attributes: ItemAnalysis; image_used: boolean }
  matches: MatchView[]
}
