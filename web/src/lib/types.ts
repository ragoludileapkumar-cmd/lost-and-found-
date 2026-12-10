export type VerificationStatus = 'unverified' | 'pending_admin' | 'verified' | 'rejected'
export type MemberRole = 'member' | 'staff' | 'security' | 'admin'

export interface Institution {
  id: string
  name: string
  code: string
  matching_weights: Record<string, number>
  valuable_threshold_inr: number
  lockout_max_attempts: number
}

export interface Profile {
  id: string
  full_name: string
  email: string
  institution_id: string | null
  institutional_id_number: string | null
  member_type: string
  role: MemberRole
  is_super_admin: boolean
  verification_status: VerificationStatus
  preferred_lang: string
}

export interface CampusZone {
  id: string
  institution_id: string
  name: string
  code: string
  x_norm: number
  y_norm: number
  adjacent_zone_ids: string[]
  lost_count?: number
  found_count?: number
  total_activity?: number
}

export interface LostClaim {
  id: string
  institution_id: string
  claimant_id: string
  title: string
  description: string
  category: string
  attributes: Record<string, unknown>
  photo_paths: string[]
  zone_id: string | null
  location_detail: string | null
  lost_at: string
  is_valuable: boolean
  estimated_value_inr: number | null
  suspicious_score: number
  suspicious_reasons: string[]
  duplicate_of_id: string | null
  status: string
  is_demo: boolean
  created_at: string
}

export interface FoundReportPublic {
  id: string
  institution_id: string
  finder_id: string
  title: string
  public_description: string
  category: string
  attributes: Record<string, unknown>
  photo_paths: string[]
  zone_id: string | null
  location_detail: string | null
  found_at: string
  is_valuable: boolean
  estimated_value_inr: number | null
  inventory_code: string | null
  status: string
  is_demo: boolean
  created_at: string
}

export interface MatchRecord {
  id: string
  institution_id: string
  lost_claim_id: string
  found_report_id: string
  total_score: number
  score_breakdown: {
    vec: number
    attr: number
    cat: number
    loc: number
    time: number
    weights?: Record<string, number>
  }
  explanation: string
  status: string
  is_demo: boolean
  created_at: string
  found_reports_public?: FoundReportPublic
  lost_claims?: LostClaim
}

export interface AgentRun {
  id: string
  workflow_id: string
  agent_name: string
  input_refs: Record<string, unknown>
  output_summary: Record<string, unknown>
  model_or_mode: string
  is_demo: boolean
  duration_ms: number
  status: string
  error_message: string | null
  created_at: string
}
