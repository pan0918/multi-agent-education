import type { ConversationDetail, ConversationSummary, LearningProgress, LLMConfig, LLMRuntimeConfig } from './types'

const BASE = '/api/v1'

export async function fetchProgress(learnerId: string): Promise<LearningProgress> {
  const res = await fetch(`${BASE}/progress/${learnerId}`)
  if (!res.ok) throw new Error(`Failed to fetch progress: ${res.status}`)
  return res.json()
}

export async function fetchKnowledgeGraph(): Promise<{
  nodes: Array<{ id: string; name: string; difficulty: number; prerequisites: string[]; tags: string[] }>
  learning_order: string[]
}> {
  const res = await fetch(`${BASE}/knowledge-graph`)
  if (!res.ok) throw new Error(`Failed to fetch knowledge graph: ${res.status}`)
  return res.json()
}

export async function fetchConversations(learnerId: string): Promise<ConversationSummary[]> {
  const res = await fetch(`${BASE}/conversations/${learnerId}`)
  if (!res.ok) throw new Error(`Failed to fetch conversations: ${res.status}`)
  const data = await res.json()
  return data.sessions || []
}

export async function createConversation(learnerId: string, knowledgeId: string): Promise<ConversationDetail> {
  const res = await fetch(`${BASE}/conversations`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ learner_id: learnerId, knowledge_id: knowledgeId }),
  })
  if (!res.ok) throw new Error(`Failed to create conversation: ${res.status}`)
  return res.json()
}

export async function fetchConversation(learnerId: string, sessionId: string): Promise<ConversationDetail> {
  const res = await fetch(`${BASE}/conversations/${learnerId}/${sessionId}`)
  if (!res.ok) throw new Error(`Failed to fetch conversation: ${res.status}`)
  return res.json()
}

export async function clearConversations(learnerId: string): Promise<{ status: string; message: string }> {
  const res = await fetch(`${BASE}/conversations/${learnerId}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(`Failed to clear conversations: ${res.status}`)
  return res.json()
}

export async function saveLLMConfig(config: LLMConfig): Promise<{ status: string }> {
  const res = await fetch(`${BASE}/settings/llm`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(config),
  })
  if (!res.ok) throw new Error(`Failed to save LLM config: ${res.status}`)
  return res.json()
}

export async function fetchLLMConfig(): Promise<LLMRuntimeConfig> {
  const res = await fetch(`${BASE}/settings/llm`)
  if (!res.ok) throw new Error(`Failed to fetch LLM config: ${res.status}`)
  return res.json()
}

export async function testLLMConnection(config: LLMConfig): Promise<{ status: string; message: string }> {
  const res = await fetch(`${BASE}/settings/llm/test`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(config),
  })
  if (!res.ok) throw new Error(`Failed to test connection: ${res.status}`)
  return res.json()
}
