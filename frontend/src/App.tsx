import { useCallback, useEffect, useState } from 'react'
import Sidebar from './components/Sidebar'
import ChatView from './components/ChatView'
import ProgressView from './components/ProgressView'
import SettingsView from './components/SettingsView'
import { useChat } from './hooks/useChat'
import { fetchLLMConfig } from './lib/api'
import type { ViewType } from './lib/types'

export default function App() {
  const [view, setView] = useState<ViewType>('chat')
  const [learnerId] = useState('student_001')
  const [selectedKnowledgeId, setSelectedKnowledgeId] = useState('quadratic_eq')
  const [llmConfigured, setLLMConfigured] = useState(false)
  const [loadingLLMConfig, setLoadingLLMConfig] = useState(true)
  const {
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
    clearLearningRecords,
  } = useChat(learnerId)

  const refreshLLMConfig = useCallback(async () => {
    setLoadingLLMConfig(true)
    try {
      const runtime = await fetchLLMConfig()
      setLLMConfigured(runtime.has_api_key)
    } catch {
      setLLMConfigured(false)
    } finally {
      setLoadingLLMConfig(false)
    }
  }, [])

  useEffect(() => {
    refreshLLMConfig()
  }, [refreshLLMConfig])

  return (
    <div className="h-screen overflow-hidden p-0 text-[var(--dt-text)] sm:p-2">
      <div className="dt-shell mx-auto flex h-screen max-w-[1586px] overflow-hidden rounded-none sm:h-[calc(100vh-1rem)] sm:rounded-[22px]">
        <Sidebar current={view} onChange={setView} />
        <main className="min-w-0 flex-1 overflow-hidden bg-[var(--dt-panel)]">
          {view === 'chat' && (
              <ChatView
                learnerId={learnerId}
                messages={messages}
                events={events}
                activeSessionId={activeSessionId}
                loadingSession={loadingSession}
                selectedKnowledgeId={selectedKnowledgeId}
                connected={connected}
                llmConfigured={llmConfigured}
                loadingLLMConfig={loadingLLMConfig}
                onKnowledgeChange={setSelectedKnowledgeId}
                onOpenSettings={() => setView('settings')}
                onSendMessage={sendMessage}
                onSubmitAnswer={submitAnswer}
                onRequestHint={requestHint}
                onLoadSession={loadSession}
                onStartNewSession={startNewSession}
                onClearLearningRecords={clearLearningRecords}
              />
            )}
            {view === 'progress' && <ProgressView learnerId={learnerId} events={events} />}
          {view === 'settings' && <SettingsView onConfigSaved={refreshLLMConfig} />}
        </main>
      </div>
    </div>
  )
}
