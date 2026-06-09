import { BarChart3, BookOpenCheck, ChevronDown, GraduationCap, Monitor, Settings } from 'lucide-react'
import type { ViewType } from '../lib/types'

const NAV_ITEMS: Array<{ id: ViewType; icon: typeof BookOpenCheck; label: string; desc: string }> = [
  { id: 'chat', icon: BookOpenCheck, label: '学习工作台', desc: '对话、建议与学习上下文' },
  { id: 'progress', icon: BarChart3, label: '学习进度', desc: '掌握度、强弱项与总结' },
  { id: 'settings', icon: Settings, label: '模型设置', desc: 'LLM 配置与连接测试' },
]

export default function Sidebar({
  current,
  onChange,
}: {
  current: ViewType
  onChange: (view: ViewType) => void
}) {
  return (
    <aside className="hidden w-[260px] shrink-0 border-r border-[var(--dt-line)] bg-[#fffaf6] px-3 py-4 lg:flex lg:flex-col">
      <div className="flex items-center gap-3 px-1">
        <div className="flex h-10 w-10 items-center justify-center rounded-[13px] bg-[var(--dt-orange)] text-white">
          <GraduationCap className="h-5 w-5" strokeWidth={2.4} />
        </div>
        <div>
          <div className="text-[19px] font-semibold leading-6">DeepTutor</div>
          <div className="text-[12px] text-[var(--dt-muted)]">AI 教学助手平台</div>
        </div>
      </div>

      <div className="mt-5 h-px bg-[var(--dt-line)]" />

      <nav className="mt-4 space-y-2">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon
          const isActive = current === item.id

          return (
            <button
              key={item.id}
              onClick={() => onChange(item.id)}
              className={`flex w-full items-center gap-3 rounded-[10px] px-3 py-2.5 text-left transition ${
                isActive
                  ? 'bg-[var(--dt-orange-soft)] text-[var(--dt-orange-dark)]'
                  : 'text-[var(--dt-text)] hover:bg-[#fff3ea]'
              }`}
            >
              <Icon className={`h-5 w-5 ${isActive ? 'text-[var(--dt-orange)]' : 'text-[#5f554f]'}`} strokeWidth={2.2} />
              <div>
                <div className="text-[15px] font-semibold">{item.label}</div>
                <div className="text-[12px] text-[var(--dt-muted)]">{item.desc}</div>
              </div>
            </button>
          )
        })}
      </nav>

      <div className="mt-auto space-y-3">
        <div className="dt-card p-3">
          <div className="flex items-center gap-2 text-[13px] text-[var(--dt-text)]">
            <span className="h-2.5 w-2.5 rounded-full bg-[#39ad72]" />
            Python Mesh Runtime
          </div>
          <div className="mt-1 text-[18px] font-semibold text-[var(--dt-green)]">在线</div>
          <div className="text-[12px] text-[var(--dt-muted)]">服务运行正常</div>
          <div className="mt-2 flex h-6 items-end gap-1.5 opacity-65">
            {[12, 17, 10, 25, 18, 36, 24, 19].map((height, index) => (
              <span key={index} className="w-3 rounded-full bg-[#9ddab9]" style={{ height }} />
            ))}
          </div>
        </div>

        <div className="dt-card flex items-center gap-3 p-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-full bg-[#2f3a45] text-white">
            <GraduationCap className="h-5 w-5" />
          </div>
          <div className="min-w-0 flex-1">
            <div className="truncate text-[14px] font-medium">DeepTutor 用户</div>
            <div className="mt-1 inline-flex rounded-full bg-[#fff2df] px-2 py-0.5 text-[11px] text-[#a26016]">教育版</div>
          </div>
          <ChevronDown className="h-4 w-4 text-[var(--dt-muted)]" />
        </div>
      </div>

      <div className="mt-3 flex items-center gap-2 px-1 text-[12px] text-[var(--dt-faint)]">
        <Monitor className="h-4 w-4" />
        Python Mesh Runtime
      </div>
    </aside>
  )
}
