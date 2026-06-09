const AGENT_STYLES: Record<string, string> = {
  AssessmentAgent: 'bg-[rgba(65,119,166,0.1)] text-[#356685] border-[rgba(65,119,166,0.16)]',
  TutorAgent: 'bg-[rgba(75,122,93,0.12)] text-[#3f664d] border-[rgba(75,122,93,0.16)]',
  CurriculumAgent: 'bg-[rgba(188,122,49,0.12)] text-[#996127] border-[rgba(188,122,49,0.18)]',
  HintAgent: 'bg-[rgba(126,100,150,0.12)] text-[#6c5384] border-[rgba(126,100,150,0.18)]',
  EngagementAgent: 'bg-[rgba(162,88,80,0.12)] text-[#8b4c45] border-[rgba(162,88,80,0.18)]',
  api: 'bg-[rgba(103,85,75,0.08)] text-[var(--color-text-secondary)] border-[var(--color-border)]',
  system: 'bg-[rgba(103,85,75,0.08)] text-[var(--color-text-secondary)] border-[var(--color-border)]',
}

const AGENT_NAMES: Record<string, string> = {
  AssessmentAgent: '评估 Agent',
  TutorAgent: 'Tutor Agent',
  CurriculumAgent: '课程 Agent',
  HintAgent: '提示 Agent',
  EngagementAgent: '互动 Agent',
  api: '系统',
  system: '系统',
}

export default function AgentBadge({ source }: { source: string }) {
  const styleClass = AGENT_STYLES[source] || AGENT_STYLES.system
  const name = AGENT_NAMES[source] || source

  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-1 text-[11px] font-semibold tracking-[0.02em] ${styleClass}`}>
      {name}
    </span>
  )
}
