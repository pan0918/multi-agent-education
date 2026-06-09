import { useEffect, useMemo, useState, type ReactNode } from 'react'
import {
  AlertTriangle,
  BarChart3,
  BookOpen,
  Clock3,
  ClipboardList,
  Info,
  RefreshCw,
  Star,
  Target,
  TrendingUp,
} from 'lucide-react'
import { fetchProgress } from '../lib/api'
import type { AgentEvent, LearningProgress } from '../lib/types'

export default function ProgressView({ learnerId, events }: { learnerId: string; events: AgentEvent[] }) {
  const [progress, setProgress] = useState<LearningProgress | null>(null)
  const [loading, setLoading] = useState(false)
  const masteryEventCount = useMemo(
    () => events.filter((event) => event.event_type === 'assessment.mastery_updated').length,
    [events],
  )

  const load = async () => {
    setLoading(true)
    try {
      setProgress(await fetchProgress(learnerId))
    } catch {
      console.error('Failed to load progress')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [learnerId])

  useEffect(() => {
    if (masteryEventCount > 0) load()
  }, [masteryEventCount])

  const p = progress?.progress
  const mastery = p ? Math.round(p.avg_mastery * 100) : null
  const accuracy = p ? Math.round(p.accuracy * 100) : null
  const masteryRows = useMemo(() => buildMasteryRows(progress), [progress])
  const trendValues = useMemo(() => buildTrendValues(events), [events])
  const trendPoints = buildTrendPoints(trendValues)
  const latestTrend = trendValues[trendValues.length - 1]
  const weakPoints = progress?.weak_points?.slice(0, 3) || []
  const adviceItems = buildAdviceItems(progress)

  return (
    <div className="h-full overflow-hidden bg-[var(--dt-panel)]">
      <div className="mx-auto flex h-full max-w-[1240px] flex-col gap-3 px-6 py-4">
        <header className="relative shrink-0 px-1 py-2">
          <h1 className="text-[28px] font-semibold leading-tight">把学习数据收敛成可行动的判断</h1>
          <p className="mt-2 text-[14px] text-[var(--dt-muted)]">不只是展示数字，更帮助老师与学生理解掌握程度、薄弱点与下一步策略。</p>
          <button onClick={load} disabled={loading} className="dt-btn-ghost absolute right-0 top-5 inline-flex h-9 items-center gap-2 px-3 text-[13px]">
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            刷新数据
          </button>
          <img src="/deeptutor-book.png" alt="" className="pointer-events-none absolute right-[135px] top-[-8px] h-[88px] w-[230px] object-contain" />
        </header>

        <section className="grid shrink-0 gap-3 md:grid-cols-2 xl:grid-cols-4">
          <MetricCard icon={<TrendingUp className="h-8 w-8" />} label="平均掌握度" value={mastery == null ? '--' : `${mastery}%`} sub={p ? `${p.total_knowledge_points} 个知识点已有记录` : '答题后自动生成'} tone="orange" />
          <MetricCard icon={<BarChart3 className="h-8 w-8" />} label="连续正确率" value={accuracy == null ? '--' : `${accuracy}%`} sub={p ? `${p.total_correct} / ${p.total_attempts} 次回答正确` : '等待学习行为'} tone="green" />
          <MetricCard icon={<ClipboardList className="h-8 w-8" />} label="已完成练习" value={p ? `${p.total_attempts}` : '--'} sub={p ? '来自后端学习模型' : '尚未产生练习记录'} tone="purple" />
          <MetricCard icon={<Clock3 className="h-8 w-8" />} label="本轮事件" value={`${events.length}`} sub="WebSocket 实时事件数" tone="blue" />
        </section>

        <section className="grid min-h-0 gap-3 xl:grid-cols-[1fr_1.25fr]">
          <div className="dt-card p-4">
            <SectionTitle title="知识点掌握度分布" />
            <div className="mt-4 space-y-3">
              {masteryRows.length > 0 ? (
                masteryRows.map((row) => (
                  <div key={row.id}>
                    <div className="grid grid-cols-[100px_1fr_40px] items-center gap-3 text-[13px]">
                      <span className="truncate text-[var(--dt-muted)]">{row.label}</span>
                      <div className="h-2 overflow-hidden rounded-full bg-[#f1e8df]">
                        <div className="h-full rounded-full bg-gradient-to-r from-[#d85b1e] to-[#ff9a55]" style={{ width: `${row.value}%` }} />
                      </div>
                      <span className="text-right text-[var(--dt-muted)]">{row.value}%</span>
                    </div>
                  </div>
                ))
              ) : (
                <EmptyData text="开始答题后，这里会按知识点展示真实掌握度。" />
              )}
            </div>
            {masteryRows.length > 0 && (
              <div className="mt-3 grid grid-cols-[100px_1fr_40px] gap-3 text-[11px] text-[var(--dt-faint)]">
                <span />
                <div className="flex justify-between">
                  <span>0%</span>
                  <span>20%</span>
                  <span>40%</span>
                  <span>60%</span>
                  <span>80%</span>
                  <span>100%</span>
                </div>
                <span />
              </div>
            )}
          </div>

          <div className="dt-card p-4">
            <div className="flex items-center justify-between">
              <SectionTitle title="近期学习趋势" />
              <span className="dt-btn-ghost inline-flex h-8 items-center px-3 text-[13px]">本轮会话</span>
            </div>
            <div className="relative mt-4 h-[168px] overflow-hidden rounded-[12px] bg-[#fffdfb]">
              <div className="absolute inset-x-10 bottom-9 top-4 border-b border-l border-[#eadfd5]" />
              {[0, 1, 2, 3].map((line) => (
                <div key={line} className="absolute left-10 right-6 border-t border-dashed border-[#efe4db]" style={{ top: 18 + line * 32 }} />
              ))}
              {trendPoints.length > 1 ? (
                <>
                  <svg className="absolute inset-x-10 bottom-7 top-4 h-[118px] w-[calc(100%-4rem)] overflow-visible" viewBox="0 0 560 178" preserveAspectRatio="none">
                    <polygon points={`${trendPoints} 560,178 0,178`} fill="rgba(216,91,30,0.08)" />
                    <polyline points={trendPoints} fill="none" stroke="#d85b1e" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
                    <circle cx="560" cy={masteryToY(latestTrend || 0)} r="8" fill="#fff" stroke="#d85b1e" strokeWidth="4" />
                  </svg>
                  <div className="absolute right-6 top-10 rounded-[8px] border border-[#ffd8c2] bg-[#fff0e6] px-3 py-1.5 text-[13px] font-medium text-[var(--dt-orange)]">{Math.round((latestTrend || 0) * 100)}%</div>
                </>
              ) : (
                <div className="absolute inset-0 grid place-items-center px-8 text-center text-[14px] leading-6 text-[var(--dt-muted)]">
                  本轮会话产生多次掌握度更新后，趋势线会自动绘制出来。
                </div>
              )}
            </div>
          </div>
        </section>

        <section className="grid min-h-0 flex-1 gap-3 overflow-hidden xl:grid-cols-3">
          <BottomPanel title="薄弱项诊断" icon={<AlertTriangle className="h-4 w-4" />}>
            {weakPoints.length > 0 ? (
              weakPoints.map((item) => (
                <Issue key={item.id} label={labelForKnowledge(item.id)} status={item.mastery < 0.4 ? '较弱' : '待提升'} desc={`当前掌握度 ${Math.round(item.mastery * 100)}%，建议优先巩固并复盘错因。`} />
              ))
            ) : (
              <EmptyData text="还没有识别出薄弱项，继续答题后系统会自动诊断。" />
            )}
          </BottomPanel>

          <BottomPanel title="学习建议" icon={<Target className="h-4 w-4" />}>
            {adviceItems.map((item) => (
              <Advice key={item.title} icon={item.icon} title={item.title} desc={item.desc} tone={item.tone} />
            ))}
          </BottomPanel>

          <BottomPanel title="学习概况总结" icon={<Info className="h-4 w-4" />}>
            <p className="line-clamp-3 rounded-[12px] border border-[var(--dt-line)] bg-[#fffdfb] p-3 text-[13px] leading-5 text-[var(--dt-muted)]">
              {buildSummary(progress)}
            </p>
            <div className="mt-2 rounded-[12px] border border-[#f3dac9] bg-[#fff8f3] px-3 py-1.5 text-[13px] font-semibold text-[var(--dt-orange)]">
              <Star className="mr-2 inline h-4 w-4" />
              {p && p.total_attempts > 0 ? '继续保持，系统正在根据你的表现微调建议！' : '完成第一轮练习后，这里会生成学习判断。'}
            </div>
          </BottomPanel>
        </section>
      </div>
    </div>
  )
}

function MetricCard({ icon, label, value, sub, tone }: { icon: ReactNode; label: string; value: string; sub: string; tone: 'orange' | 'green' | 'purple' | 'blue' }) {
  const toneClass = {
    orange: 'bg-[#fff1e8] text-[var(--dt-orange)]',
    green: 'bg-[#edf8f2] text-[var(--dt-green)]',
    purple: 'bg-[#f4efff] text-[var(--dt-purple)]',
    blue: 'bg-[#eef5ff] text-[var(--dt-blue)]',
  }[tone]
  return (
    <div className="dt-card flex items-center gap-4 p-4">
      <div className={`grid h-[54px] w-[54px] place-items-center rounded-[16px] ${toneClass}`}>{icon}</div>
      <div>
        <div className="text-[14px] font-medium">{label}</div>
        <div className={`mt-1 text-[26px] font-semibold ${tone === 'orange' ? 'text-[var(--dt-orange)]' : tone === 'green' ? 'text-[var(--dt-green)]' : tone === 'blue' ? 'text-[var(--dt-blue)]' : 'text-[var(--dt-purple)]'}`}>{value}</div>
        <div className="text-[12px] text-[var(--dt-muted)]">{sub}</div>
      </div>
    </div>
  )
}

function SectionTitle({ title }: { title: string }) {
  return (
    <div className="flex items-center gap-2 text-[15px] font-semibold">
      {title}
      <Info className="h-4 w-4 text-[var(--dt-faint)]" />
    </div>
  )
}

function BottomPanel({ title, icon, children }: { title: string; icon: ReactNode; children: ReactNode }) {
  return (
    <section className="dt-card min-h-0 overflow-hidden p-3.5">
      <div className="mb-2.5 flex items-center gap-2 text-[15px] font-semibold">
        <span className="text-[var(--dt-orange)]">{icon}</span>
        {title}
      </div>
      <div className="space-y-2.5">{children}</div>
    </section>
  )
}

function Issue({ label, status, desc }: { label: string; status: string; desc: string }) {
  return (
    <div className="flex items-center gap-3">
      <div className="grid h-9 w-9 shrink-0 place-items-center rounded-[12px] bg-[#fff3e8] text-[var(--dt-orange)]">
        <AlertTriangle className="h-5 w-5" />
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span className="text-[14px] font-medium">{label}</span>
          <span className="rounded-full bg-[#fff0e6] px-2 py-0.5 text-[12px] text-[var(--dt-orange)]">{status}</span>
        </div>
        <p className="mt-0.5 line-clamp-1 text-[12px] text-[var(--dt-muted)]">{desc}</p>
      </div>
      <button className="dt-btn-ghost h-8 shrink-0 px-3 text-[12px] text-[var(--dt-orange)]">去练习</button>
    </div>
  )
}

function Advice({ icon, title, desc, tone }: { icon: ReactNode; title: string; desc: string; tone: 'blue' | 'green' | 'purple' }) {
  const toneClass = tone === 'blue' ? 'bg-[#eef5ff] text-[var(--dt-blue)]' : tone === 'green' ? 'bg-[#edf8f2] text-[var(--dt-green)]' : 'bg-[#f4efff] text-[var(--dt-purple)]'
  return (
    <div className="flex items-center gap-3">
      <div className={`grid h-9 w-9 shrink-0 place-items-center rounded-[12px] ${toneClass}`}>{icon}</div>
      <div>
        <div className="text-[14px] font-medium">{title}</div>
        <p className="mt-0.5 line-clamp-1 text-[12px] text-[var(--dt-muted)]">{desc}</p>
      </div>
    </div>
  )
}

function EmptyData({ text }: { text: string }) {
  return <p className="rounded-[12px] border border-dashed border-[#eadfd5] bg-[#fffdfb] px-4 py-4 text-center text-[13px] leading-5 text-[var(--dt-muted)]">{text}</p>
}

function buildMasteryRows(progress: LearningProgress | null) {
  const rows = [
    ...(progress?.weak_points || []),
    ...(progress?.strong_points || []),
  ]

  const unique = new Map<string, number>()
  rows.forEach((item) => {
    unique.set(item.id, Math.round(item.mastery * 100))
  })

  return Array.from(unique.entries())
    .map(([id, value]) => ({ id, label: labelForKnowledge(id), value }))
    .sort((a, b) => a.value - b.value)
}

function buildTrendValues(events: AgentEvent[]) {
  return events
    .filter((event) => event.event_type === 'assessment.mastery_updated')
    .map((event) => asNumber(event.data.mastery))
    .filter((value) => value > 0)
    .slice(-8)
}

function buildTrendPoints(values: number[]) {
  if (values.length < 2) return ''
  const maxIndex = values.length - 1
  return values
    .map((value, index) => {
      const x = Math.round((index / maxIndex) * 560)
      const y = Math.round(masteryToY(value))
      return `${x},${y}`
    })
    .join(' ')
}

function masteryToY(value: number) {
  return 178 - Math.min(Math.max(value, 0), 1) * 178
}

function buildAdviceItems(progress: LearningProgress | null): Array<{ icon: ReactNode; title: string; desc: string; tone: 'blue' | 'green' | 'purple' }> {
  const weak = progress?.weak_points || []
  const items: Array<{ icon: ReactNode; title: string; desc: string; tone: 'blue' | 'green' | 'purple' }> = weak.slice(0, 2).map((item, index) => ({
    icon: index === 0 ? <Target className="h-5 w-5" /> : <BookOpen className="h-5 w-5" />,
    title: `优先巩固${labelForKnowledge(item.id)}`,
    desc: `当前掌握度 ${Math.round(item.mastery * 100)}%，建议先做针对性练习。`,
    tone: index === 0 ? 'blue' : 'green',
  }))

  items.push({
    icon: <BarChart3 className="h-5 w-5" />,
    title: progress?.progress?.total_attempts ? '保持稳定的学习节奏' : '先完成一次答题',
    desc: progress?.progress?.total_attempts ? '继续通过答题和追问积累判断依据。' : '系统会根据第一次真实行为建立学习画像。',
    tone: 'purple',
  })

  return items
}

function buildSummary(progress: LearningProgress | null) {
  const p = progress?.progress
  if (!p || p.total_attempts === 0) {
    return '当前还没有足够的学习行为可供判断。完成答题或提问后，系统会汇总掌握度、正确率和薄弱知识点。'
  }

  const weak = progress?.weak_points?.[0]
  const strong = progress?.strong_points?.[0]
  const parts = [`已记录 ${p.total_attempts} 次练习，整体正确率 ${Math.round(p.accuracy * 100)}%，平均掌握度 ${Math.round(p.avg_mastery * 100)}%。`]
  if (strong) parts.push(`${labelForKnowledge(strong.id)} 是当前较稳定的知识点。`)
  if (weak) parts.push(`${labelForKnowledge(weak.id)} 仍需要优先关注。`)
  return parts.join('')
}

function labelForKnowledge(id: string) {
  const labels: Record<string, string> = {
    quadratic_eq: '一元二次方程',
    factoring: '因式分解',
    completing_square: '配方法',
    discriminant: '判别式',
    vieta: '韦达定理',
  }
  return labels[id] || id
}

function asNumber(value: unknown) {
  return typeof value === 'number' && Number.isFinite(value) ? value : 0
}
