const BASE = '/api'

async function request<T = any>(path: string, opts: RequestInit = {}): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...opts.headers },
    ...opts,
  })
  return res.json()
}

export function get<T = any>(path: string): Promise<T> {
  return request<T>(path)
}

export function post<T = any>(path: string, body?: any): Promise<T> {
  return request<T>(path, { method: 'POST', body: JSON.stringify(body) })
}

// ── Templates ──

export interface Template {
  _id: string
  domain: string
  description: string
  knowledge_structure: string
  progression_model: string
  pedagogy_flow: any[]
}

export function listTemplates(): Promise<{ success: boolean; templates: Template[] }> {
  return get('/templates')
}

// ── Rooms ──

export interface RoomMeta {
  current_node_name: string
  progress_pct: number
  bkt_overview: { overall: number; mastered: number; total: number }
  domain: string
}

export interface Room {
  id: string
  domain: string
  status: string
  current_stage: number
  current_learning_stage: string
  retry_count: number
  node_visits: number[]
  bkt_scores: Record<string, number>
  updated_at: string
  _meta?: RoomMeta
}

export interface RoomSummary extends Room {
  _meta: RoomMeta
}

export function listRooms(): Promise<{ success: boolean; rooms: RoomSummary[] }> {
  return get('/rooms')
}

export function createRoom(templateId: string): Promise<{ success: boolean; room: Room; error?: string }> {
  return post('/rooms', { template_id: templateId })
}

export function getRoom(id: string): Promise<{ success: boolean; room: Room }> {
  return get(`/rooms/${id}`)
}

// ── Framework（方法论框架服务）──

export interface StageProtocolInfo {
  stage: string
  label: string
  recommended_actions: string[]
  success_signals: string[]
  allowed_deviations: string[]
}

export interface DomainGuideInfo {
  knowledge_structure: string
  progression_model: string
  teaching_notes: string[]
  progression_notes: string[]
}

export interface LearnerInfo {
  node_index: number
  total_nodes: number
  node_stage: string
  learning_stage: string
  retry_count: number
  max_retries: number
  mastery: Record<string, number>
  visits: number[]
}

export interface DeviationInfo {
  agent: string
  reason: string
  target: string
}

export interface FrameworkInfo {
  stage_protocol: StageProtocolInfo
  domain_guide: DomainGuideInfo
  learner: LearnerInfo
  deviation_history: DeviationInfo[]
  recommended_stage?: string
  deviation_applied?: boolean
  deviation_target?: string | null
  deviations?: DeviationInfo[]
}

export function getFramework(roomId: string): Promise<{ success: boolean; framework: FrameworkInfo }> {
  return get(`/rooms/${roomId}/framework`)
}

// ── Learning ──

export interface AgentMessage {
  role: string
  content: string
  type?: string
  stage?: string
  reasoning?: string
  tool?: string
  tool_result?: any
}

export interface LearnContext {
  status?: string
  room: Room
  current_node: any
  state_machine: any
  total_stages: number
  current_stage_index: number
  bkt?: BKTSummary
  framework?: FrameworkInfo
}

export interface BKTSummary {
  total_points: number
  mastered: number
  overall_mastery: number
  points: Record<string, { p_mastered: number; history_len: number }>
}

export interface StepResult {
  status?: string
  messages: AgentMessage[]
  room: Room
  state_machine: any
  current_node: any
  total_stages: number
  current_stage_index: number
  bkt?: BKTSummary
  framework?: FrameworkInfo
}

export function startLearn(roomId: string): Promise<{ success: boolean } & LearnContext> {
  return post(`/rooms/${roomId}/learn`)
}

export function learnStep(roomId: string, message: string): Promise<{ success: boolean } & StepResult> {
  return post(`/rooms/${roomId}/step`, { message })
}
