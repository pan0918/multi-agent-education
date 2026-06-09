import { useEffect, useState, type ReactNode } from 'react'
import {
  Check,
  Database,
  Globe,
  KeyRound,
  Puzzle,
  Save,
  ShieldCheck,
  SlidersHorizontal,
  TestTube2,
  UserRound,
  Waves,
} from 'lucide-react'
import { fetchLLMConfig, saveLLMConfig, testLLMConnection } from '../lib/api'
import type { LLMConfig } from '../lib/types'

const PROVIDERS = [
  { value: 'openai', label: 'OpenAI', desc: '官方 OpenAI 模型接口', icon: UserRound, badge: '推荐' },
  { value: 'minimax', label: 'MiniMax', desc: '适配 MiniMax-M2.7 等模型', icon: Waves },
  { value: 'custom', label: '自定义兼容', desc: '兼容 OpenAI 格式的第三方接口', icon: Puzzle },
]

interface Props {
  onConfigSaved?: () => void
}

export default function SettingsView({ onConfigSaved }: Props) {
  const [config, setConfig] = useState<LLMConfig>({
    provider: 'openai',
    api_key: '',
    base_url: 'https://api.openai.com/v1',
    model: 'gpt-4o',
  })
  const [temperature, setTemperature] = useState('0.70')
  const [maxTokens, setMaxTokens] = useState('2048')
  const [testing, setTesting] = useState(false)
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const [loadingConfig, setLoadingConfig] = useState(true)
  const [hasStoredKey, setHasStoredKey] = useState(false)
  const [result, setResult] = useState<{ status: 'ok' | 'error'; message: string } | null>(null)

  useEffect(() => {
    const loadConfig = async () => {
      try {
        const runtime = await fetchLLMConfig()
        setConfig((prev) => ({
          ...prev,
          provider: runtime.provider,
          base_url: runtime.base_url,
          model: runtime.model,
          api_key: '',
        }))
        setHasStoredKey(runtime.has_api_key)
      } catch {
        console.error('Failed to load saved LLM config')
      } finally {
        setLoadingConfig(false)
      }
    }

    loadConfig()
  }, [])

  const handleProviderChange = (provider: string) => {
    setConfig((prev) => ({
      ...prev,
      provider: provider as LLMConfig['provider'],
      base_url: provider === 'minimax' ? 'https://api.minimax.chat/v1' : provider === 'openai' ? 'https://api.openai.com/v1' : prev.base_url,
      model: provider === 'minimax' ? 'MiniMax-M2.7' : provider === 'openai' ? 'gpt-4o' : prev.model,
    }))
    setHasStoredKey(false)
  }

  const handleTest = async () => {
    setTesting(true)
    setResult(null)
    try {
      const response = await testLLMConnection(config)
      setResult({ status: 'ok', message: response.message || '连接测试已完成' })
    } catch (error) {
      setResult({ status: 'error', message: error instanceof Error ? error.message : '连接测试失败' })
    } finally {
      setTesting(false)
    }
  }

  const handleSave = async () => {
    setSaving(true)
    setResult(null)
    try {
      await saveLLMConfig(config)
      setSaved(true)
      setHasStoredKey(Boolean(config.api_key || hasStoredKey))
      onConfigSaved?.()
      setResult({ status: 'ok', message: '配置已保存，后端 Agent 会使用新的模型设置。' })
      setTimeout(() => setSaved(false), 1800)
    } catch (error) {
      setResult({ status: 'error', message: error instanceof Error ? error.message : '保存失败' })
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="h-full overflow-hidden bg-[var(--dt-panel)]">
      <div className="mx-auto flex h-full max-w-[1240px] flex-col gap-3 px-6 py-4">
        <header className="relative shrink-0 overflow-hidden px-1 py-2">
          <h1 className="text-[28px] font-semibold leading-tight">连接并配置你的教学模型</h1>
          <p className="mt-2 text-[14px] text-[var(--dt-muted)]">
            支持 OpenAI、MiniMax 与 OpenAI 兼容接口，为 Tutor Agent、Hint Agent 等提供实时生成能力。
          </p>
          <img src="/deeptutor-book.png" alt="" className="pointer-events-none absolute right-0 top-[-8px] h-[92px] w-[240px] object-contain" />
        </header>

        <section className="grid min-h-0 flex-1 gap-3 xl:grid-cols-[360px_1fr]">
          <div className="dt-card p-4">
            <h2 className="text-[17px] font-semibold">选择模型提供商</h2>
            <p className="mt-1 text-[13px] text-[var(--dt-muted)]">根据你的需求选择合适的模型服务商</p>
            <div className="mt-4 space-y-3">
              {PROVIDERS.map((provider) => {
                const Icon = provider.icon
                const isActive = config.provider === provider.value
                return (
                  <button
                    key={provider.value}
                    onClick={() => handleProviderChange(provider.value)}
                    className={`flex w-full items-center gap-4 rounded-[12px] border p-3.5 text-left transition ${
                      isActive ? 'border-[var(--dt-orange)] bg-[#fffaf6]' : 'border-[var(--dt-line)] bg-white hover:border-[#e5cbb9]'
                    }`}
                  >
                    <span className={`grid h-12 w-12 place-items-center rounded-full ${provider.value === 'openai' ? 'bg-[#2f7658] text-white' : provider.value === 'minimax' ? 'bg-[#fff1f6] text-[#e73572]' : 'bg-[#edf8f2] text-[#2d7e60]'}`}>
                      <Icon className="h-6 w-6" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-[16px] font-semibold">{provider.label}</span>
                      <span className="mt-1 block text-[12px] text-[var(--dt-muted)]">{provider.desc}</span>
                    </span>
                    {provider.badge && <span className="rounded-full bg-[#fff1e8] px-3 py-1 text-[12px] text-[var(--dt-orange)]">{provider.badge}</span>}
                    {isActive && <Check className="h-5 w-5 text-[var(--dt-orange)]" />}
                  </button>
                )
              })}
            </div>
          </div>

          <div className="dt-card p-4">
            <h2 className="text-[17px] font-semibold">连接配置</h2>
            <p className="mt-1 text-[13px] text-[var(--dt-muted)]">
              {loadingConfig ? '正在读取当前生效配置...' : '填写接口信息以连接到所选的模型服务'}
            </p>
            <div className="mt-4 space-y-3">
              <Field label="API Key" icon={<KeyRound className="h-4 w-4" />}>
                <div className="flex gap-3">
                  <div className="relative flex-1">
                    <input
                      type="password"
                      value={config.api_key}
                      onChange={(event) => setConfig((prev) => ({ ...prev, api_key: event.target.value }))}
                      placeholder="sk-..."
                      className="dt-input h-10 px-3.5 text-[14px]"
                    />
                  </div>
                  <button onClick={handleTest} disabled={testing} className="dt-btn-ghost h-10 px-4 text-[13px] text-[var(--dt-orange)]">
                    {testing ? '检查中...' : '检查密钥'}
                  </button>
                </div>
                <p className="mt-1 text-[11px] text-[var(--dt-faint)]">
                  {hasStoredKey && !config.api_key
                    ? '当前服务端已经保存了密钥；如需替换，重新输入后保存即可。'
                    : '输入你的 API Key，密钥会写入当前运行中的后端服务。'}
                </p>
              </Field>

              <Field label="Base URL" icon={<Globe className="h-4 w-4" />}>
                <input
                  value={config.base_url}
                  onChange={(event) => setConfig((prev) => ({ ...prev, base_url: event.target.value }))}
                  className="dt-input h-10 px-3.5 text-[14px]"
                />
                <p className="mt-1 text-[11px] text-[var(--dt-faint)]">接口的基础地址，默认使用 OpenAI 官方地址。</p>
              </Field>

              <Field label="模型名称" icon={<Database className="h-4 w-4" />}>
                <input
                  value={config.model}
                  onChange={(event) => setConfig((prev) => ({ ...prev, model: event.target.value }))}
                  className="dt-input h-10 px-3.5 text-[14px]"
                />
                <p className="mt-1 text-[11px] text-[var(--dt-faint)]">例如：gpt-4o、gpt-4-turbo、gpt-3.5-turbo 等。</p>
              </Field>

              <div className="grid gap-3 md:grid-cols-2">
                <Field label="温度" icon={<SlidersHorizontal className="h-4 w-4" />}>
                  <input value={temperature} onChange={(event) => setTemperature(event.target.value)} className="dt-input h-10 px-3.5 text-[14px]" />
                  <p className="mt-1 text-[11px] text-[var(--dt-faint)]">控制输出的随机性，值越高越有创造性。</p>
                </Field>
                <Field label="最大输出长度" icon={<Database className="h-4 w-4" />}>
                  <input value={maxTokens} onChange={(event) => setMaxTokens(event.target.value)} className="dt-input h-10 px-3.5 text-[14px]" />
                  <p className="mt-1 text-[11px] text-[var(--dt-faint)]">单次生成的最大 token 数，建议 512-4096。</p>
                </Field>
              </div>

              <div className="grid gap-3 md:grid-cols-2">
                <button onClick={handleTest} disabled={testing} className="dt-btn-ghost inline-flex h-10 items-center justify-center gap-2 text-[14px] text-[var(--dt-green)]">
                  <TestTube2 className="h-4 w-4" />
                  {testing ? '测试中...' : '测试连接'}
                </button>
                <button onClick={handleSave} disabled={saving} className="dt-btn-primary inline-flex h-10 items-center justify-center gap-2 text-[14px] font-semibold">
                  <Save className="h-4 w-4" />
                  {saving ? '保存中...' : saved ? '已保存' : '保存配置'}
                </button>
              </div>
              {result && (
                <div
                  className={`rounded-[12px] border px-4 py-2 text-[12px] ${
                    result.status === 'ok'
                      ? 'border-[#cde8d8] bg-[#f2fbf6] text-[var(--dt-green)]'
                      : 'border-[#f3c9b5] bg-[#fff7f2] text-[var(--dt-orange)]'
                  }`}
                >
                  {result.message}
                </div>
              )}
            </div>
          </div>
        </section>

        <section className="grid shrink-0 gap-3 md:grid-cols-3">
          <InfoCard icon={<UserRound className="h-7 w-7" />} title="个性化回复" body="配置成功后，Tutor Agent 和 Hint Agent 会优先生成更贴近当前知识点和掌握度的回复。" tone="green" />
          <InfoCard icon={<ShieldCheck className="h-7 w-7" />} title="配置门禁" body="未配置模型时，学习工作台会先引导你完成连接，避免产生看似真实的模板回复。" tone="blue" />
          <InfoCard icon={<Puzzle className="h-7 w-7" />} title="兼容接口" body="除了 OpenAI 与 MiniMax，你也可以接入任何兼容 OpenAI 格式的接口与模型。" tone="purple" />
        </section>
      </div>
    </div>
  )
}

function Field({ label, icon, children }: { label: string; icon: ReactNode; children: ReactNode }) {
  return (
    <label className="block">
      <div className="mb-1.5 flex items-center gap-2 text-[13px] font-medium">
        <span className="text-[var(--dt-muted)]">{icon}</span>
        {label}
      </div>
      {children}
    </label>
  )
}

function InfoCard({ icon, title, body, tone }: { icon: ReactNode; title: string; body: string; tone: 'green' | 'blue' | 'purple' }) {
  const toneClass = tone === 'green' ? 'bg-[#edf8f2] text-[var(--dt-green)]' : tone === 'blue' ? 'bg-[#eef5ff] text-[var(--dt-blue)]' : 'bg-[#f4efff] text-[var(--dt-purple)]'
  return (
    <div className="dt-card flex items-center gap-4 p-3.5">
      <div className={`grid h-11 w-11 shrink-0 place-items-center rounded-full ${toneClass}`}>{icon}</div>
      <div>
        <h3 className="text-[15px] font-semibold">{title}</h3>
        <p className="mt-0.5 line-clamp-2 text-[12px] leading-5 text-[var(--dt-muted)]">{body}</p>
      </div>
    </div>
  )
}
