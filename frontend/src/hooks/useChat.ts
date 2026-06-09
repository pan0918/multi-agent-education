import { useState, useCallback, useRef, useEffect } from 'react'
import type { ChatMessage, AgentEvent, ConversationDetail } from '../lib/types'
import { useWebSocket } from './useWebSocket'
import { clearConversations, createConversation, fetchConversation } from '../lib/api'

let msgIdCounter = 0
function genId() {
  return `msg_${Date.now()}_${++msgIdCounter}`
}

/** 将 Agent 事件转换为对话消息 */
function eventsToMessages(events: AgentEvent[]): ChatMessage[] {
  const messages: ChatMessage[] = []

  for (const event of events) {
    if (event.source === 'api') continue

    const data = event.data

    // Tutor 回复
    if (event.event_type === 'tutor.teaching_response' && data.response) {
      messages.push({
        id: event.id || genId(),
        role: 'assistant',
        content: String(data.response),
        timestamp: event.timestamp,
        agentSource: event.source,
        knowledgeId: String(data.knowledge_id || ''),
        mastery: data.mastery as number | undefined,
        masteryLevel: String(data.difficulty_level || ''),
      })
    }

    // 提示回复
    if (event.event_type === 'hint.response' && data.hint_text) {
      messages.push({
        id: event.id || genId(),
        role: 'assistant',
        content: String(data.hint_text),
        timestamp: event.timestamp,
        agentSource: event.source,
        knowledgeId: String(data.knowledge_id || ''),
        hintLevel: data.hint_level as number | undefined,
      })
    }

    // 鼓励消息
    if (event.event_type === 'engagement.encouragement' && data.message) {
      messages.push({
        id: event.id || genId(),
        role: 'assistant',
        content: String(data.message),
        timestamp: event.timestamp,
        agentSource: event.source,
      })
    }

    if (event.event_type === 'llm.not_configured' && data.message) {
      messages.push({
        id: event.id || genId(),
        role: 'assistant',
        content: String(data.message),
        timestamp: event.timestamp || new Date().toISOString(),
        agentSource: 'system',
        knowledgeId: String(data.knowledge_id || ''),
      })
    }
  }

  return messages
}

function conversationToMessages(conversation: ConversationDetail): ChatMessage[] {
  return conversation.messages.map((message) => ({
    id: message.id,
    role: message.role,
    content: message.content,
    timestamp: message.timestamp,
    agentSource: message.agent_source || undefined,
    knowledgeId: message.knowledge_id,
    mastery: message.metadata?.mastery as number | undefined,
    masteryLevel: String(message.metadata?.difficulty_level || ''),
    hintLevel: message.metadata?.hint_level as number | undefined,
  }))
}

export function useChat(learnerId: string) {
  const { events, connected, send, clearEvents } = useWebSocket(learnerId)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null)
  const [loadingSession, setLoadingSession] = useState(false)
  const lastEventCountRef = useRef(0)

  // 从 WebSocket 事件中提取 AI 回复并追加
  useEffect(() => {
    if (events.length > lastEventCountRef.current) {
      const newEvents = events.slice(lastEventCountRef.current)
      lastEventCountRef.current = events.length
      const sessionId = newEvents
        .map((event) => event.data.session_id)
        .find((value): value is string => typeof value === 'string' && value.length > 0)
      if (sessionId) setActiveSessionId(sessionId)
      const aiMessages = eventsToMessages(newEvents)
      if (aiMessages.length > 0) {
        setMessages(prev => [...prev, ...aiMessages])
      }
    }
  }, [events])

  /** 发送消息（提问/对话） */
  const sendMessage = useCallback((content: string, knowledgeId: string) => {
    const userMsg: ChatMessage = {
      id: genId(),
      role: 'user',
      content,
      timestamp: new Date().toISOString(),
      knowledgeId,
    }
    setMessages(prev => [...prev, userMsg])

    send({
      action: 'message',
      message: content,
      knowledge_id: knowledgeId,
      session_id: activeSessionId,
    })
  }, [activeSessionId, send])

  /** 提交答题结果 */
  const submitAnswer = useCallback((knowledgeId: string, isCorrect: boolean) => {
    send({
      action: 'submit',
      knowledge_id: knowledgeId,
      is_correct: isCorrect,
      time_spent_seconds: 0,
      session_id: activeSessionId,
    })
  }, [activeSessionId, send])

  const requestHint = useCallback((knowledgeId: string) => {
    send({
      action: 'hint',
      knowledge_id: knowledgeId,
      session_id: activeSessionId,
    })
  }, [activeSessionId, send])

  const loadSession = useCallback(async (sessionId: string) => {
    setLoadingSession(true)
    try {
      const conversation = await fetchConversation(learnerId, sessionId)
      setActiveSessionId(conversation.id)
      setMessages(conversationToMessages(conversation))
      clearEvents()
      lastEventCountRef.current = 0
      return conversation
    } finally {
      setLoadingSession(false)
    }
  }, [clearEvents, learnerId])

  const startNewSession = useCallback(async (knowledgeId: string) => {
    setLoadingSession(true)
    try {
      const conversation = await createConversation(learnerId, knowledgeId)
      send({ action: 'clear_conversation' })
      setActiveSessionId(conversation.id)
      setMessages([])
      clearEvents()
      lastEventCountRef.current = 0
      return conversation
    } finally {
      setLoadingSession(false)
    }
  }, [clearEvents, learnerId, send])

  const clearMessages = useCallback(() => {
    send({ action: 'clear_conversation' })
    setActiveSessionId(null)
    setMessages([])
    clearEvents()
    lastEventCountRef.current = 0
  }, [clearEvents, send])

  const clearLearningRecords = useCallback(async () => {
    await clearConversations(learnerId)
    send({ action: 'clear_learning_records' })
    setActiveSessionId(null)
    setMessages([])
    clearEvents()
    lastEventCountRef.current = 0
  }, [clearEvents, learnerId, send])

  return {
    messages,
    events,
    connected,
    activeSessionId,
    loadingSession,
    sendMessage,
    submitAnswer,
    requestHint,
    loadSession,
    startNewSession,
    clearMessages,
    clearLearningRecords,
  }
}
