import { useEffect, useRef, useState, type ReactNode } from 'react'
import { CheckCircle2, Lightbulb, RefreshCw, Send, XCircle } from 'lucide-react'
import KnowledgeSelector from './KnowledgeSelector'

interface Props {
  knowledgeId: string
  onKnowledgeChange: (knowledgeId: string) => void
  onSendMessage: (message: string, knowledgeId: string) => void
  onSubmitAnswer: (knowledgeId: string, isCorrect: boolean) => void
  onRequestHint: (knowledgeId: string) => void
  disabled?: boolean
  disabledReason?: string
}

export default function ChatComposer({
  knowledgeId,
  onKnowledgeChange,
  onSendMessage,
  onSubmitAnswer,
  onRequestHint,
  disabled,
  disabledReason,
}: Props) {
  const [message, setMessage] = useState('')
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    const el = textareaRef.current
    if (el) {
      el.style.height = '40px'
      el.style.height = `${Math.min(el.scrollHeight, 76)}px`
    }
  }, [message])

  const handleSend = () => {
    const trimmed = message.trim()
    if (!trimmed || disabled) return
    onSendMessage(trimmed, knowledgeId)
    setMessage('')
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  return (
    <div className="border-t border-[var(--dt-line)] px-4 py-3">
      {disabledReason && (
        <div className="mb-2 rounded-[12px] border border-[#f0d8c8] bg-[#fff8f3] px-3 py-2 text-[12px] text-[var(--dt-muted)]">
          {disabledReason}
        </div>
      )}
      <div className="flex items-end gap-2">
        <textarea
          ref={textareaRef}
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={disabledReason || '输入你的问题、困惑或解题思路...'}
          disabled={disabled}
          rows={1}
          className="dt-input min-h-[40px] flex-1 resize-none px-3.5 py-2 text-[14px] leading-6"
        />
        <button
          onClick={handleSend}
          disabled={!message.trim() || disabled}
          className="dt-btn-primary grid h-10 w-10 place-items-center"
          aria-label="发送"
        >
          <Send className="h-5 w-5" />
        </button>
      </div>

      <div className="mt-2 grid grid-cols-2 gap-2 xl:grid-cols-4">
        <QuickButton icon={<CheckCircle2 className="h-5 w-5" />} title="答对了" desc="记录正确" onClick={() => onSubmitAnswer(knowledgeId, true)} disabled={disabled} />
        <QuickButton icon={<XCircle className="h-5 w-5" />} title="答错了" desc="记录薄弱点" onClick={() => onSubmitAnswer(knowledgeId, false)} disabled={disabled} />
        <QuickButton icon={<RefreshCw className="h-5 w-5" />} title="再追问" desc="继续对话" onClick={() => onSendMessage('我想再深入理解这个知识点。', knowledgeId)} disabled={disabled} />
        <QuickButton icon={<Lightbulb className="h-5 w-5" />} title="要提示" desc="只要一步提示" onClick={() => onRequestHint(knowledgeId)} disabled={disabled} />
      </div>

      <div className="mt-2 max-w-[240px]">
        <KnowledgeSelector value={knowledgeId} onChange={onKnowledgeChange} compact />
      </div>
    </div>
  )
}

function QuickButton({
  icon,
  title,
  desc,
  onClick,
  disabled,
}: {
  icon: ReactNode
  title: string
  desc: string
  onClick: () => void
  disabled?: boolean
}) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className="dt-soft-card flex items-center gap-2.5 px-3 py-2 text-left transition hover:border-[#e0c6b5] disabled:opacity-50"
    >
      <span className="grid h-8 w-8 place-items-center rounded-full bg-[#fff1e8] text-[var(--dt-orange)]">{icon}</span>
      <span>
        <span className="block text-[13px] font-semibold">{title}</span>
        <span className="block text-[11px] text-[var(--dt-muted)]">{desc}</span>
      </span>
    </button>
  )
}
