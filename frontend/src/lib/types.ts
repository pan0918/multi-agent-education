/** Agent 事件 */
export interface AgentEvent {
  id?: string
  event_type: string
  source: string
  data: Record<string, unknown>
  timestamp: string
}

/** 对话消息 */
export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  timestamp: string
  agentSource?: string       // AI 回复来自哪个 Agent
  knowledgeId?: string       // 相关知识点
  mastery?: number           // 掌握度变化
  masteryLevel?: string      // 掌握等级
  hintLevel?: number         // 提示级别
  events?: AgentEvent[]      // 触发的原始事件
}

/** 持久化学习会话摘要 */
export interface ConversationSummary {
  id: string
  learner_id: string
  knowledge_id: string
  title: string
  created_at: string
  updated_at: string
  message_count: number
  latest_message: string
  latest_progress?: LearningProgress['progress'] | null
}

/** 持久化学习会话详情 */
export interface ConversationDetail extends ConversationSummary {
  messages: Array<{
    id: string
    role: 'user' | 'assistant'
    content: string
    timestamp: string
    knowledge_id: string
    agent_source?: string | null
    metadata?: Record<string, unknown>
  }>
  progress_snapshots: Array<{
    id: string
    session_id: string
    learner_id: string
    created_at: string
    reason: string
    progress: LearningProgress
  }>
}

/** 知识点 */
export interface KnowledgePoint {
  id: string
  name: string
  category: string
}

/** 学习进度 */
export interface LearningProgress {
  learner_id: string
  progress?: {
    total_knowledge_points: number
    avg_mastery: number
    total_attempts: number
    total_correct: number
    accuracy: number
    level_distribution: Record<string, number>
  }
  weak_points?: Array<{ id: string; mastery: number }>
  strong_points?: Array<{ id: string; mastery: number }>
}

/** LLM 配置 */
export interface LLMConfig {
  provider: 'openai' | 'minimax' | 'custom'
  api_key: string
  base_url: string
  model: string
}

export interface LLMRuntimeConfig {
  provider: 'openai' | 'minimax' | 'custom'
  base_url: string
  model: string
  has_api_key: boolean
}

/** 页面视图 */
export type ViewType = 'chat' | 'progress' | 'settings'
