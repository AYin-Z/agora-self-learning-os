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
  pedagogy_flow: any[]
}

export function listTemplates(): Promise<{ success: boolean; templates: Template[] }> {
  return get('/templates')
}

export function getTemplate(id: string): Promise<{ success: boolean; blueprint: any }> {
  return get(`/templates/${id}`)
}

// ── Rooms ──

export interface Room {
  id: string
  domain: string
  status: string
  current_stage: number
  current_learning_stage: string
  retry_count: number
}

export function listRooms(): Promise<{ success: boolean; rooms: Room[] }> {
  return get('/rooms')
}

export function createRoom(templateId: string): Promise<{ success: boolean; room: Room; error?: string }> {
  return post('/rooms', { template_id: templateId })
}

export function getRoom(id: string): Promise<{ success: boolean; room: Room }> {
  return get(`/rooms/${id}`)
}

// ── Learning ──

export interface LearnContext {
  status: string
  room: Room
  current_node: any
  state_machine: any
  total_stages: number
  current_stage_index: number
  bkt?: BKTSummary
}

export interface BKTSummary {
  total_points: number
  mastered: number
  overall_mastery: number
  points: Record<string, { p_mastered: number; history_len: number }>
}

export interface StepResult {
  status?: string
  messages: Array<{ role: string; content: string; type?: string; stage?: string; prompt?: string; tool?: string; result?: any }>
  room: Room
  state_machine: any
  current_node: any
  total_stages: number
  current_stage_index: number
  bkt?: BKTSummary
}

export function startLearn(roomId: string): Promise<{ success: boolean } & LearnContext> {
  return post(`/rooms/${roomId}/learn`)
}

export function learnStep(roomId: string, message: string): Promise<{ success: boolean } & StepResult> {
  return post(`/rooms/${roomId}/step`, { message })
}
