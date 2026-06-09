import { ChevronDown } from 'lucide-react'
import { CATEGORIES, KNOWLEDGE_POINTS } from '../lib/knowledge'

export default function KnowledgeSelector({
  value,
  onChange,
  compact = false,
}: {
  value: string
  onChange: (id: string) => void
  compact?: boolean
}) {
  return (
    <div className="relative">
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={`dt-input appearance-none pr-9 text-[14px] ${compact ? 'h-10 px-3' : 'h-11 px-4'}`}
      >
        {CATEGORIES.map((cat) => (
          <optgroup key={cat} label={cat}>
            {KNOWLEDGE_POINTS.filter((kp) => kp.category === cat).map((kp) => (
              <option key={kp.id} value={kp.id}>
                {kp.name}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
      <ChevronDown className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--dt-muted)]" />
    </div>
  )
}
