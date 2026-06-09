import { Bot, UserRound } from 'lucide-react'
import type { ChatMessage as MessageType } from '../lib/types'

export default function ChatMessage({ message }: { message: MessageType }) {
  const isUser = message.role === 'user'

  return (
    <div className={`mb-5 flex items-start gap-3 animate-fade-in-up ${isUser ? 'justify-end' : 'justify-start'}`}>
      {!isUser && (
        <div className="grid h-10 w-10 shrink-0 place-items-center rounded-full border border-[#f2d7c6] bg-[#fff1e8] text-[var(--dt-orange)]">
          <Bot className="h-5 w-5" />
        </div>
      )}

      <div className={`max-w-[72%] ${isUser ? 'text-right' : 'text-left'}`}>
        <div className={`mb-1 flex items-center gap-2 text-[12px] text-[var(--dt-muted)] ${isUser ? 'justify-end' : 'justify-start'}`}>
          <span>{isUser ? '你' : 'DeepTutor'}</span>
          <span>{new Date(message.timestamp).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })}</span>
        </div>
        <div
          className={`rounded-[12px] border px-4 py-3 text-[14px] leading-7 whitespace-pre-wrap ${
            isUser
              ? 'border-[#eaded3] bg-[#fffdfb] text-[var(--dt-text)]'
              : 'border-[#f0d8c8] bg-[#fff8f3] text-[var(--dt-text)]'
          }`}
        >
          {message.content}
        </div>
      </div>

      {isUser && (
        <div className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-[#fff1e8] text-[var(--dt-orange)]">
          <UserRound className="h-5 w-5" />
        </div>
      )}
    </div>
  )
}
