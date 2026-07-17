import { useState, useRef, useEffect, useCallback } from 'react'
import { Send, Square } from 'lucide-react'
import { feedbackApi, queryStream } from '../api'
import type { Citation } from '../api'
import MessageBubble from './MessageBubble'
import WelcomeScreen from './WelcomeScreen'
import ScrollButton from './ScrollButton'
import LoadingIndicator from './LoadingIndicator'
import Toast from './Toast'
import type { ToastData } from './Toast'
import Sidebar from './Sidebar'
import PapersTab from './PapersTab'

interface AgentReasoningEntry {
  agent: string
  content: string
}

interface Message {
  role: 'user' | 'assistant'
  content: string
  citations?: Citation[]
  queryId?: string
  agentReasoning?: AgentReasoningEntry[]
}

type Tab = 'chat' | 'papers'

export default function ChatBox() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [toasts, setToasts] = useState<ToastData[]>([])
  const [waitingFirstToken, setWaitingFirstToken] = useState(false)
  const [activeTab, setActiveTab] = useState<Tab>('chat')
  const [agentMode, setAgentMode] = useState(true)
  const scrollRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const abortRef = useRef<AbortController | null>(null)
  const lastUserRef = useRef('')
  const requestIdRef = useRef(0)

  const isFirstMessage = messages.length === 0 && !loading

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  function scrollToBottom() {
    requestAnimationFrame(() => {
      scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' })
    })
  }

  function addToast(type: 'error' | 'success', message: string) {
    const id = Date.now().toString()
    setToasts((prev) => [...prev, { id, type, message }])
  }

  const removeToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id))
  }, [])

  const handleFeedback = useCallback((queryId: string, rating: number) => {
    const userMsg = messages.find(
      (m, i) => m.role === 'user' && messages[i + 1]?.role === 'assistant' && messages[i + 1]?.queryId === queryId
    )
    const assistantMsg = messages.find((m) => m.role === 'assistant' && m.queryId === queryId)
    feedbackApi({
      query_id: queryId,
      rating,
      query: userMsg?.content ?? '',
      answer: assistantMsg?.content ?? '',
    })
  }, [messages])

  function handleSelect(query: string) {
    setInput(query)
    inputRef.current?.focus()
    handleSend(query)
  }

  function handleStop() {
    abortRef.current?.abort()
    setLoading(false)
    setWaitingFirstToken(false)
  }

  function handleClear() {
    setMessages([])
    inputRef.current?.focus()
  }

  async function handleSend(query?: string, replace?: boolean) {
    const text = query ?? input
    if (!text.trim() || loading) return

    const currentRequestId = ++requestIdRef.current
    if (currentRequestId > 1) {
      return
    }

    lastUserRef.current = text

    if (replace) {
      setMessages((prev) => prev.slice(0, -2))
    }

    const userMsg: Message = { role: 'user', content: text }
    const assistantMsg: Message = { role: 'assistant', content: '', agentReasoning: [] }

    setMessages((prev) => [...prev, userMsg, assistantMsg])
    setInput('')
    setLoading(true)
    setWaitingFirstToken(true)

    const controller = new AbortController()
    abortRef.current = controller

    try {
      await queryStream(
        { query: text, top_k: 5, agent_mode: agentMode, show_agent_reasoning: agentMode },
        {
          onMeta(query_id) {
            setMessages((prev) => {
              const copy = [...prev]
              const last = copy[copy.length - 1]
              if (last.role === 'assistant') {
                copy[copy.length - 1] = { ...last, queryId: query_id }
              }
              return copy
            })
          },
          onToken(token) {
            setWaitingFirstToken(false)
            setMessages((prev) => {
              const copy = [...prev]
              const last = copy[copy.length - 1]
              if (last.role === 'assistant') {
                copy[copy.length - 1] = { ...last, content: last.content + token }
              }
              return copy
            })
          },
          onAgentReasoning(agent, content) {
            setMessages((prev) => {
              const copy = [...prev]
              const last = copy[copy.length - 1]
              if (last.role === 'assistant') {
                const trace = last.agentReasoning ?? []
                copy[copy.length - 1] = { ...last, agentReasoning: [...trace, { agent, content }] }
              }
              return copy
            })
          },
          onDone(citations, query_id, agent_reasoning) {
            setMessages((prev) => {
              const copy = [...prev]
              const last = copy[copy.length - 1]
              if (last.role === 'assistant') {
                copy[copy.length - 1] = {
                  ...last,
                  citations,
                  queryId: query_id,
                  agentReasoning: last.agentReasoning && last.agentReasoning.length > 0
                    ? last.agentReasoning
                    : (agent_reasoning ?? []),
                }
              }
              return copy
            })
            setLoading(false)
            setWaitingFirstToken(false)
          },
          onError(message) {
            setMessages((prev) => {
              const copy = [...prev]
              copy[copy.length - 1] = { role: 'assistant', content: `Error: ${message}` }
              return copy
            })
            setLoading(false)
            setWaitingFirstToken(false)
            addToast('error', message)
          },
        },
        controller.signal,
      )
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        setLoading(false)
        setWaitingFirstToken(false)
        return
      }
      console.error('Stream error:', err)
      const msg = err instanceof Error ? err.message : 'Request failed'
      setMessages((prev) => {
        const copy = [...prev]
        copy[copy.length - 1] = { role: 'assistant', content: `Error: ${msg}` }
        return copy
      })
      setLoading(false)
      setWaitingFirstToken(false)
      addToast('error', msg)
    } finally {
      requestIdRef.current = 0
    }
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    handleSend()
  }

  function handleKeyDown(e: React.KeyboardEvent) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
    if (e.key === 'Escape') {
      if (loading) {
        handleStop()
      } else if (toasts.length > 0) {
        setToasts([])
      }
    }
  }

  function autoResize() {
    const el = inputRef.current
    if (el) {
      el.style.height = 'auto'
      el.style.height = `${Math.min(el.scrollHeight, 160)}px`
    }
  }

  function handleRetry() {
    const text = lastUserRef.current
    if (text) handleSend(text, true)
  }

  return (
    <div className="relative flex h-screen w-full flex-col overflow-hidden bg-gray-950">
      <Sidebar
        activeTab={activeTab}
        onTabChange={setActiveTab}
        onClear={handleClear}
        showClear={activeTab === 'chat' && messages.length > 0}
        agentMode={agentMode}
        onToggleAgentMode={() => setAgentMode(!agentMode)}
      />

      <div className="relative flex-1 flex flex-col overflow-hidden">
          {activeTab === 'chat' ? (
            <>

              <div
                ref={scrollRef}
                className="relative flex-1 overflow-y-auto scroll-smooth"
                role="log"
                aria-live="polite"
                aria-label="Chat messages"
              >
                {isFirstMessage ? (
                  <WelcomeScreen onSelect={handleSelect} />
                ) : (
                  <>
                    <div className="space-y-4 px-4 py-4 lg:px-6">
                      {messages.map((msg, i) => {
                        const isLastAssistant = i === messages.length - 1 && msg.role === 'assistant'
                        const showLoading = waitingFirstToken && isLastAssistant && msg.content === ''
                        return (
                          <div
                            key={i}
                            className="animate-in fade-in slide-in-from-bottom-2 duration-300"
                          >
                            <MessageBubble
                              message={msg}
                              isStreaming={loading && isLastAssistant}
                              onFeedback={handleFeedback}
                              onRetry={handleRetry}
                            />
                            {showLoading && <LoadingIndicator />}
                          </div>
                        )
                      })}
                    </div>

                    <ScrollButton containerRef={scrollRef} onScrollToBottom={scrollToBottom} />
                  </>
                )}
              </div>

              <div className="border-t border-gray-800/50 px-4 py-3 backdrop-blur-sm lg:px-6">
                <form onSubmit={handleSubmit} className="flex items-end gap-2">
                  <div className="relative flex-1">
                    <textarea
                      ref={inputRef}
                      value={input}
                      onChange={(e) => {
                        setInput(e.target.value)
                        autoResize()
                      }}
                      onKeyDown={handleKeyDown}
                      placeholder="Ask a question about AI/ML papers..."
                      disabled={loading}
                      rows={1}
                      aria-label="Message input"
                      className="w-full resize-none rounded-xl border border-gray-700/50 bg-gray-900/80 px-4 py-3 pr-12 text-sm text-gray-100 placeholder-gray-500 outline-none transition-colors focus:border-indigo-500/50 disabled:opacity-50"
                    />
                    <span className="absolute bottom-2 right-3 text-[10px] text-gray-600">
                      {loading ? (
                        <button
                          type="button"
                          onClick={handleStop}
                          className="flex h-6 w-6 items-center justify-center rounded-md bg-red-600/20 text-red-400 transition-colors hover:bg-red-600/30"
                          aria-label="Stop generation"
                        >
                          <Square className="h-3 w-3" />
                        </button>
                      ) : (
                        <kbd className="rounded border border-gray-700 bg-gray-800 px-1.5 py-0.5 font-mono text-[10px] text-gray-500">
                          ⌘K
                        </kbd>
                      )}
                    </span>
                  </div>
                  <button
                    type="submit"
                    disabled={loading || !input.trim()}
                    className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white transition-all hover:bg-indigo-500 disabled:opacity-40"
                    aria-label="Send message"
                  >
                    <Send className="h-4 w-4" />
                  </button>
                </form>
                <p className="mt-1.5 text-center text-[10px] text-gray-600">
                  Enter to send · Shift+Enter for newline · Esc to stop
                </p>
              </div>
            </>
          ) : (
            <PapersTab />
          )}

        {toasts.length > 0 && (
          <div className="fixed bottom-20 right-4 z-50 flex flex-col gap-2 lg:bottom-24">
            {toasts.map((t) => (
              <Toast key={t.id} toast={t} onDismiss={removeToast} />
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
