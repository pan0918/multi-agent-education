import { useEffect, useRef, useState, type ReactNode } from 'react'
import {
  Bookmark,
  Bot,
  CheckCircle2,
  Clock3,
  KeyRound,
  Lightbulb,
  Link,
  MessageSquareText,
  Plus,
  RefreshCw,
  Target,
  UserRound,
} from 'lucide-react'
import ChatMessage from './ChatMessage'
import ChatComposer from './ChatComposer'
import { fetchConversations, fetchProgress } from '../lib/api'
import { KNOWLEDGE_POINTS } from '../lib/knowledge'
import type { AgentEvent, ChatMessage as ChatMessageType, ConversationDetail, ConversationSummary, LearningProgress } from '../lib/types'

interface Props {
  learnerId: string
  messages: ChatMessageType[]
  events: AgentEvent[]
  activeSessionId: string | null
  loadingSession: boolean
  selectedKnowledgeId: string
  connected: boolean
  llmConfigured: boolean
  loadingLLMConfig: boolean
  onKnowledgeChange: (knowledgeId: string) => void
  onOpenSettings: () => void
  onSendMessage: (message: string, knowledgeId: string) => void
  onSubmitAnswer: (knowledgeId: string, isCorrect: boolean) => void
  onRequestHint: (knowledgeId: string) => void
  onLoadSession: (sessionId: string) => Promise<ConversationDetail>
  onStartNewSession: (knowledgeId: string) => Promise<ConversationDetail>
  onClearLearningRecords: () => Promise<void>
}

export default function ChatView({
  learnerId,
  messages,
  events,
  activeSessionId,
  loadingSession,
  selectedKnowledgeId,
  connected,
  llmConfigured,
  loadingLLMConfig,
  onKnowledgeChange,
  onOpenSettings,
  onSendMessage,
  onSubmitAnswer,
  onRequestHint,
  onLoadSession,
  onStartNewSession,
  onClearLearningRecords,
}: Props) {
  const scrollRef = useRef<HTMLDivElement>(null)
  const [progress, setProgress] = useState<LearningProgress | null>(null)
  const [loadingProgress, setLoadingProgress] = useState(false)
  const [sessions, setSessions] = useState<ConversationSummary[]>([])
  const [loadingSessions, setLoadingSessions] = useState(false)
  const [clearingRecords, setClearingRecords] = useState(false)

  useEffect(() => {
    const el = scrollRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [messages])

  const loadProgress = async () => {
    setLoadingProgress(true)
    try {
      setProgress(await fetchProgress(learnerId))
    } catch {
      console.error('Failed to load workspace progress')
    } finally {
      setLoadingProgress(false)
    }
  }

  const loadSessions = async (autoOpenLatest = false) => {
    setLoadingSessions(true)
    try {
      const nextSessions = await fetchConversations(learnerId)
      setSessions(nextSessions)
      if (autoOpenLatest && !activeSessionId && messages.length === 0 && nextSessions[0]) {
        const detail = await onLoadSession(nextSessions[0].id)
        onKnowledgeChange(detail.knowledge_id)
      }
    } catch {
      console.error('Failed to load conversations')
    } finally {
      setLoadingSessions(false)
    }
  }

  useEffect(() => {
    loadProgress()
    loadSessions(true)
  }, [learnerId])

  useEffect(() => {
    if (messages.length > 0) {
      loadProgress()
      loadSessions()
    }
  }, [messages.length, activeSessionId])

  const handleLoadSession = async (sessionId: string) => {
    const detail = await onLoadSession(sessionId)
    onKnowledgeChange(detail.knowledge_id)
    await loadProgress()
    await loadSessions()
  }

  const handleStartNewSession = async () => {
    if (!llmConfigured) {
      onOpenSettings()
      return
    }
    const detail = await onStartNewSession(selectedKnowledgeId)
    onKnowledgeChange(detail.knowledge_id)
    await loadSessions()
  }

  const handleClearLearningRecords = async () => {
    if (!window.confirm('确认清空当前学习者的所有会话、消息和进度记录吗？')) return
    setClearingRecords(true)
    try {
      await onClearLearningRecords()
      setProgress(null)
      setSessions([])
    } finally {
      setClearingRecords(false)
    }
  }

  const progressSummary = progress?.progress
  const currentTopic = KNOWLEDGE_POINTS.find((item) => item.id === selectedKnowledgeId)
  const weakPoint = progress?.weak_points?.[0]
  const accuracy = progressSummary ? `${(progressSummary.accuracy * 100).toFixed(0)}%` : '--'
  const mastery = progressSummary ? `${(progressSummary.avg_mastery * 100).toFixed(0)}%` : '--'
  const masteryValue = progressSummary ? Math.round(progressSummary.avg_mastery * 100) : 0
  const masteryLabel = progressSummary
    ? masteryValue >= 80
      ? '掌握稳定'
      : masteryValue >= 60
        ? '中等偏上'
        : '需要巩固'
    : '等待数据'
  const nextTopicEvent = findLatestEvent(events, 'curriculum.next_topic')
  const pathEvent = findLatestEvent(events, 'curriculum.path_updated')
  const reviewEvent = findLatestEvent(events, 'curriculum.review_scheduled')
  const masteryEvent = findLatestEvent(events, 'assessment.mastery_updated')
  const engagementEvent = findLatestEvent(events, 'engagement.encouragement')
  const recommendedTopic = asText(nextTopicEvent?.data.name) || asText(nextTopicEvent?.data.knowledge_id)
  const nextAction = recommendedTopic
    ? `学习「${recommendedTopic}」`
    : weakPoint
      ? `巩固「${labelForKnowledge(weakPoint.id)}」`
      : progressSummary?.total_attempts
        ? '继续当前节奏'
        : '先完成第一次答题'
  const nextActionBody =
    asText(pathEvent?.data.detail) ||
    asText(pathEvent?.data.message) ||
    asText(nextTopicEvent?.data.reason) ||
    (reviewEvent ? `当前有 ${Array.isArray(reviewEvent.data.due_now) ? reviewEvent.data.due_now.length : 0} 个复习项待处理` : '') ||
    (weakPoint ? `当前掌握度 ${(weakPoint.mastery * 100).toFixed(0)}%，建议先做巩固题` : '系统会根据答题与追问逐步生成个性化建议')
  const goalTitle = weakPoint ? `补强 ${labelForKnowledge(weakPoint.id)}` : progressSummary?.total_attempts ? `保持 ${accuracy} 正确率` : '建立连续正确率'
  const goalBody = masteryEvent
    ? `最近更新：${labelForKnowledge(asText(masteryEvent.data.knowledge_id))} ${(asNumber(masteryEvent.data.mastery) * 100).toFixed(0)}%`
    : '先完成几次答题，系统会开始给出更精细建议'
  const attentionItems = progress?.weak_points?.slice(0, 2) || []

  return (
    <div className="h-full overflow-hidden bg-[var(--dt-panel)]">
      <div className="mx-auto flex h-full max-w-[1280px] flex-col gap-3 px-4 py-4">
        <Header title="先看任务，再专注对话" subtitle="把当前知识点、学习目标与策略建议收拢到一屏，让辅导信息真正服务于学习。" />

        <section className="grid min-h-0 flex-1 gap-3 xl:grid-cols-[220px_minmax(0,1fr)_250px]">
            <ConversationRail
              sessions={sessions}
              activeSessionId={activeSessionId}
              loading={loadingSessions || loadingSession || clearingRecords}
              llmConfigured={llmConfigured}
              onSelect={handleLoadSession}
              onNew={handleStartNewSession}
              onClear={handleClearLearningRecords}
            />

          <div className="flex min-h-0 flex-col gap-3">
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
              <TaskCard
                icon={<Target className="h-5 w-5" />}
                label="当前学习主题"
                title={currentTopic?.name || '一元二次方程'}
                body={currentTopic?.id || selectedKnowledgeId}
                tag={`高中数学 · ${currentTopic?.category || '代数'}`}
                tone="orange"
              />
              <TaskCard
                icon={<RefreshCw className="h-5 w-5" />}
                label="推荐下一步"
                title={nextAction}
                body={nextActionBody}
                tone="amber"
              />
              <TaskCard
                icon={<Link className="h-5 w-5" />}
                label="当前状态"
                title={connected ? '已连接' : '连接中断'}
                body="WebSocket 实时协作"
                tag={connected ? '响应流畅 · 同步进行中' : '等待重连'}
                tone="green"
              />
              <TaskCard
                icon={<Bookmark className="h-5 w-5" />}
                label="本轮目标"
                title={goalTitle}
                body={goalBody}
                tone="amber"
              />
            </div>

            <section className="dt-card flex min-h-0 flex-1 flex-col overflow-hidden">
              <div className="flex items-center justify-between border-b border-[var(--dt-line)] px-4 py-3">
                <div className="flex items-center gap-3">
                  <div className="flex h-8 w-8 items-center justify-center rounded-[10px] bg-[#fff1e8] text-[var(--dt-orange)]">
                    <Bot className="h-5 w-5" />
                  </div>
                  <div>
                    <h2 className="text-[17px] font-semibold">AI 辅导主对话</h2>
                    <p className="text-[12px] text-[var(--dt-muted)]">与 DeepTutor 一起探索知识，逐步建立你的理解与信心。</p>
                  </div>
                </div>
                <div className="flex gap-2">
                  <button onClick={loadProgress} disabled={loadingProgress} className="dt-btn-ghost inline-flex h-9 items-center gap-2 px-3 text-[13px]">
                    <RefreshCw className={`h-4 w-4 ${loadingProgress ? 'animate-spin' : ''}`} />
                    同步进度
                  </button>
                  {messages.length > 0 && (
                    <button onClick={handleStartNewSession} className="dt-btn-ghost inline-flex h-9 items-center gap-2 px-3 text-[13px]">
                      <Plus className="h-4 w-4" />
                      新建对话
                    </button>
                  )}
                </div>
              </div>

              <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto px-4 py-3">
                {messages.length === 0 ? (
                  llmConfigured ? (
                    <EmptyConversation />
                  ) : (
                    <LLMRequiredNotice loading={loadingLLMConfig} onOpenSettings={onOpenSettings} />
                  )
                ) : (
                  <div className="mx-auto max-w-[900px]">
                    {messages.map((msg) => (
                      <ChatMessage key={msg.id} message={msg} />
                    ))}
                  </div>
                )}
              </div>

              <ChatComposer
                knowledgeId={selectedKnowledgeId}
                onKnowledgeChange={onKnowledgeChange}
                onSendMessage={onSendMessage}
                onSubmitAnswer={onSubmitAnswer}
                onRequestHint={onRequestHint}
                disabled={!connected || !llmConfigured || loadingLLMConfig}
                disabledReason={
                  loadingLLMConfig
                    ? '正在检查模型配置...'
                    : !llmConfigured
                      ? '需要先配置 LLM API Key、Base URL 和模型名称，完成后才能开始对话。'
                      : !connected
                        ? '正在连接后端服务...'
                        : undefined
                }
              />
            </section>
          </div>

          <aside className="min-h-0 space-y-2 overflow-hidden">
            <Panel title="当前知识点" icon={<Bookmark className="h-4 w-4" />}>
              <h3 className="text-[16px] font-semibold">{currentTopic?.name || selectedKnowledgeId}</h3>
              <p className="text-[12px] text-[var(--dt-muted)]">{currentTopic?.id || selectedKnowledgeId}</p>
              <p className="mt-1 text-[12px] text-[var(--dt-muted)]">高中数学 · {currentTopic?.category || '代数'}</p>
            </Panel>

            <Panel title="学习建议" icon={<Lightbulb className="h-4 w-4" />}>
              <p className="line-clamp-3 text-[13px] leading-5 text-[var(--dt-muted)]">
                {nextActionBody}
              </p>
              {engagementEvent && <p className="mt-2 line-clamp-2 text-[12px] leading-5 text-[var(--dt-orange)]">{asText(engagementEvent.data.message)}</p>}
            </Panel>

            <Panel title="平均掌握度" icon={<RefreshCw className="h-4 w-4" />}>
              <div className="flex items-center gap-4">
                <div className="grid h-[64px] w-[64px] place-items-center rounded-full border-[6px] border-[#f0dbc9] text-[20px] font-semibold text-[var(--dt-text)]">
                  {mastery}
                </div>
                <div>
                  <div className="text-[14px] font-medium">{masteryLabel}</div>
                  <div className="mt-2 h-2 w-28 overflow-hidden rounded-full bg-[#f1e8df]">
                    <div className="h-full rounded-full bg-[var(--dt-orange)]" style={{ width: `${masteryValue}%` }} />
                  </div>
                </div>
              </div>
            </Panel>

            <Panel title="正确率" icon={<CheckCircle2 className="h-4 w-4" />}>
              <div className="flex items-end justify-between">
                <span className="text-[28px] font-semibold">{accuracy}</span>
                <span className="text-[13px] text-[var(--dt-muted)]">{progressSummary ? `${progressSummary.total_correct} / ${progressSummary.total_attempts}` : '--'}</span>
              </div>
              <div className="mt-3 h-2 overflow-hidden rounded-full bg-[#f1e8df]">
                <div className="h-full rounded-full bg-[var(--dt-green)]" style={{ width: progressSummary ? `${progressSummary.accuracy * 100}%` : '0%' }} />
              </div>
            </Panel>

            <Panel title="需要关注" icon={<Target className="h-4 w-4" />}>
              {attentionItems.length > 0 ? (
                <ul className="space-y-1 text-[13px] leading-5 text-[var(--dt-muted)]">
                  {attentionItems.map((item) => (
                    <li key={item.id}>· {labelForKnowledge(item.id)}：{(item.mastery * 100).toFixed(0)}%</li>
                  ))}
                </ul>
              ) : (
                <p className="text-[13px] leading-5 text-[var(--dt-muted)]">继续答题后，系统会从真实表现中识别薄弱点。</p>
              )}
              {attentionItems.length > 0 && <button className="mt-1 text-[12px] font-medium text-[var(--dt-orange)]">查看详情 &gt;</button>}
            </Panel>
          </aside>
        </section>
      </div>
    </div>
  )
}

function Header({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <header className="relative shrink-0 overflow-hidden rounded-[18px] bg-[var(--dt-panel)] px-4 py-3">
      <div className="relative z-10">
        <h1 className="text-[28px] font-semibold leading-tight">{title}</h1>
        <p className="mt-2 text-[14px] text-[var(--dt-muted)]">{subtitle}</p>
      </div>
      <img src="/deeptutor-book.png" alt="" className="pointer-events-none absolute right-2 top-0 h-[88px] w-[240px] object-contain opacity-95" />
    </header>
  )
}

function TaskCard({
  icon,
  label,
  title,
  body,
  tag,
  tone,
}: {
  icon: ReactNode
  label: string
  title: string
  body: string
  tag?: string
  tone: 'orange' | 'green' | 'amber'
}) {
  const toneClass = tone === 'green' ? 'bg-[#eaf7ef] text-[var(--dt-green)]' : 'bg-[#fff1e8] text-[var(--dt-orange)]'

  return (
    <div className="dt-card p-3.5">
      <div className="flex items-center gap-2 text-[13px] font-medium">
        <span className={`grid h-7 w-7 place-items-center rounded-full ${toneClass}`}>{icon}</span>
        {label}
      </div>
      <div className="mt-3 text-[18px] font-semibold">{title}</div>
      <p className="mt-1 line-clamp-2 text-[13px] leading-5 text-[var(--dt-muted)]">{body}</p>
      {tag && <span className="mt-2 inline-flex rounded-full bg-[#fff0e2] px-2.5 py-0.5 text-[11px] text-[#b65a20]">{tag}</span>}
    </div>
  )
}

function Panel({ title, icon, children }: { title: string; icon: ReactNode; children: ReactNode }) {
  return (
    <section className="dt-card p-3">
      <div className="mb-2 flex items-center gap-2 text-[14px] font-semibold">
        <span className="text-[var(--dt-orange)]">{icon}</span>
        {title}
      </div>
      {children}
    </section>
  )
}

function ConversationRail({
  sessions,
  activeSessionId,
  loading,
  llmConfigured,
  onSelect,
  onNew,
  onClear,
}: {
  sessions: ConversationSummary[]
  activeSessionId: string | null
  loading: boolean
  llmConfigured: boolean
  onSelect: (sessionId: string) => void
  onNew: () => void
  onClear: () => void
}) {
  return (
    <aside className="dt-card flex min-h-0 flex-col overflow-hidden p-3">
      <div className="flex items-center justify-between">
        <div>
          <div className="flex items-center gap-2 text-[15px] font-semibold">
            <MessageSquareText className="h-4 w-4 text-[var(--dt-orange)]" />
            学习记录
          </div>
          <p className="mt-0.5 text-[12px] text-[var(--dt-muted)]">历史对话可回放继续</p>
        </div>
        <div className="flex gap-1.5">
          {sessions.length > 0 && (
            <button
              onClick={onClear}
              disabled={loading}
              className="grid h-8 w-8 place-items-center rounded-[10px] border border-[var(--dt-line)] bg-white text-[var(--dt-muted)] disabled:opacity-50"
              title="清空学习记录"
            >
              <RefreshCw className="h-4 w-4" />
            </button>
          )}
          <button
            onClick={onNew}
            disabled={loading || !llmConfigured}
            className="grid h-8 w-8 place-items-center rounded-[10px] border border-[var(--dt-line)] bg-white text-[var(--dt-orange)] disabled:opacity-50"
            title={llmConfigured ? '新建学习会话' : '先配置 LLM'}
          >
            <Plus className="h-4 w-4" />
          </button>
        </div>
      </div>

      <div className="mt-3 min-h-0 flex-1 space-y-2 overflow-y-auto pr-1">
        {sessions.length === 0 ? (
          <div className="rounded-[12px] border border-dashed border-[#eadfd5] bg-[#fffdfb] px-3 py-5 text-center text-[12px] leading-5 text-[var(--dt-muted)]">
            {loading ? '正在加载历史会话...' : '开始对话后，这里会保留每一次学习记录。'}
          </div>
        ) : (
          sessions.map((session) => {
            const active = session.id === activeSessionId
            const mastery = session.latest_progress?.avg_mastery
            return (
              <button
                key={session.id}
                onClick={() => onSelect(session.id)}
                className={`w-full rounded-[12px] border p-2.5 text-left transition ${
                  active
                    ? 'border-[#e17845] bg-[#fff3eb]'
                    : 'border-[var(--dt-line)] bg-[#fffdfb] hover:border-[#edc9b4] hover:bg-[#fff8f3]'
                }`}
              >
                <div className="line-clamp-1 text-[13px] font-semibold">{session.title || labelForKnowledge(session.knowledge_id)}</div>
                <div className="mt-1 flex items-center justify-between gap-2 text-[11px] text-[var(--dt-muted)]">
                  <span className="line-clamp-1">{labelForKnowledge(session.knowledge_id)}</span>
                  <span>{session.message_count} 条</span>
                </div>
                <p className="mt-1 line-clamp-2 min-h-8 text-[12px] leading-4 text-[var(--dt-muted)]">
                  {session.latest_message || '还没有消息，点击继续学习。'}
                </p>
                <div className="mt-2 flex items-center justify-between text-[11px] text-[var(--dt-faint)]">
                  <span className="inline-flex items-center gap-1">
                    <Clock3 className="h-3.5 w-3.5" />
                    {formatSessionTime(session.updated_at)}
                  </span>
                  <span>{typeof mastery === 'number' ? `${Math.round(mastery * 100)}%` : '--'}</span>
                </div>
              </button>
            )
          })
        )}
      </div>
    </aside>
  )
}

function EmptyConversation() {
  return (
    <div className="flex h-full min-h-[210px] items-center justify-center">
      <div className="max-w-[560px] text-center">
        <div className="mx-auto grid h-12 w-12 place-items-center rounded-[16px] bg-[#fff1e8] text-[var(--dt-orange)]">
          <Bot className="h-7 w-7" />
        </div>
        <h3 className="mt-4 text-[22px] font-semibold">开始一轮真正有上下文的辅导</h3>
        <p className="mt-2 text-[14px] leading-6 text-[var(--dt-muted)]">
          先选择一个知识点，再发送问题或点击“答对 / 答错”。系统会同步生成教学反馈、提示和学习建议。
        </p>
        <div className="mt-5 grid gap-3 sm:grid-cols-3">
          <MiniAction icon={<UserRound className="h-5 w-5" />} title="先答题" text="先独立作答" />
          <MiniAction icon={<RefreshCw className="h-5 w-5" />} title="再追问" text="深入理解" />
          <MiniAction icon={<Lightbulb className="h-5 w-5" />} title="看建议" text="获取策略" />
        </div>
      </div>
    </div>
  )
}

function LLMRequiredNotice({ loading, onOpenSettings }: { loading: boolean; onOpenSettings: () => void }) {
  return (
    <div className="flex h-full min-h-[210px] items-center justify-center">
      <div className="max-w-[560px] text-center">
        <div className="mx-auto grid h-12 w-12 place-items-center rounded-[16px] bg-[#fff1e8] text-[var(--dt-orange)]">
          <KeyRound className="h-7 w-7" />
        </div>
        <h3 className="mt-4 text-[22px] font-semibold">先配置教学模型</h3>
        <p className="mt-2 text-[14px] leading-6 text-[var(--dt-muted)]">
          {loading
            ? '正在读取当前模型配置...'
            : '当前还没有可用的 LLM 配置。请先填写 API Key、Base URL 和模型名称，完成后再开始真实对话。'}
        </p>
        <button
          onClick={onOpenSettings}
          disabled={loading}
          className="dt-btn-primary mt-5 inline-flex h-10 items-center gap-2 px-5 text-[14px] font-semibold disabled:opacity-60"
        >
          <KeyRound className="h-4 w-4" />
          去配置 LLM
        </button>
      </div>
    </div>
  )
}

function MiniAction({ icon, title, text }: { icon: ReactNode; title: string; text: string }) {
  return (
    <div className="dt-soft-card p-3 text-left">
      <div className="flex items-center gap-2 text-[14px] font-semibold text-[var(--dt-text)]">
        <span className="text-[var(--dt-orange)]">{icon}</span>
        {title}
      </div>
      <p className="mt-1 text-[12px] text-[var(--dt-muted)]">{text}</p>
    </div>
  )
}

function labelForKnowledge(id: string) {
  return KNOWLEDGE_POINTS.find((item) => item.id === id)?.name || id
}

function findLatestEvent(events: AgentEvent[], type: string) {
  for (let index = events.length - 1; index >= 0; index -= 1) {
    if (events[index].event_type === type) return events[index]
  }
  return undefined
}

function asText(value: unknown) {
  return typeof value === 'string' ? value : ''
}

function asNumber(value: unknown) {
  return typeof value === 'number' && Number.isFinite(value) ? value : 0
}

function formatSessionTime(value: string) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleDateString('zh-CN', { month: '2-digit', day: '2-digit' })
}
