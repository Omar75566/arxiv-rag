import { useState } from 'react'
import { Bot, Copy, Check, User, ThumbsUp, ThumbsDown, RefreshCw } from 'lucide-react'
import type { Citation, AgentReasoningEntry } from '../api'
import AgentTracePanel from './AgentTracePanel'
import CitationCard from './CitationCard'
import MarkdownRenderer from './MarkdownRenderer'

interface Message {
  role: 'user' | 'assistant'
  content: string
  citations?: Citation[]
  queryId?: string
  agentReasoning?: AgentReasoningEntry[]
}

interface Props {
  message: Message
  isStreaming?: boolean
  onFeedback?: (queryId: string, rating: number) => void
  onRetry?: () => void
}

export default function MessageBubble({ message, isStreaming, onFeedback, onRetry }: Props) {
  const isUser = message.role === 'user'
  const isError = !isUser && message.content.startsWith('Error:')
  const [copied, setCopied] = useState(false)
  const [feedbackGiven, setFeedbackGiven] = useState<number | null>(null)

  const handleCopy = () => {
    navigator.clipboard.writeText(message.content)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  const handleFeedback = (rating: number) => {
    if (feedbackGiven !== null || !message.queryId) return
    setFeedbackGiven(rating)
    onFeedback?.(message.queryId, rating)
  }

  return (
    <div className={`flex items-start gap-3 ${isUser ? 'flex-row-reverse' : ''}`}>
      <div
        className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${
          isUser ? 'bg-indigo-600' : isError ? 'bg-red-700' : 'bg-gray-700'
        }`}
      >
        {isUser ? (
          <User className="h-4 w-4 text-white" />
        ) : (
          <Bot className="h-4 w-4 text-indigo-300" />
        )}
      </div>

      <div className={`group max-w-[80%] ${isUser ? 'items-end' : 'items-start'} flex flex-col`}>
        <div
          className={`rounded-2xl px-4 py-3 ${
            isUser
              ? 'bg-indigo-600 text-white rounded-br-sm'
              : isError
                ? 'bg-red-900/30 text-red-200 border border-red-800/30 rounded-bl-sm'
                : 'bg-gray-800/80 text-gray-100 rounded-bl-sm'
          }`}
        >
          {isUser ? (
            <p className="text-sm whitespace-pre-wrap">{message.content}</p>
          ) : (
            <div className="prose prose-invert prose-sm max-w-none">
              <MarkdownRenderer content={message.content} />
              {isStreaming && (
                <span className="inline-block h-4 w-2 animate-pulse bg-indigo-400 ml-0.5 rounded-sm" />
              )}
            </div>
          )}
        </div>

        {!isUser && (
          <div className="mt-1">
            {message.agentReasoning && message.agentReasoning.length > 0 && (
              <AgentTracePanel entries={message.agentReasoning} />
            )}
            <div className="mt-1 flex items-center gap-2">
            {message.citations && message.citations.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {message.citations.map((c, i) => (
                  <CitationCard key={i} citation={c} index={i} />
                ))}
              </div>
            )}
            {!isStreaming && message.content && (
              <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                <button
                  type="button"
                  onClick={handleCopy}
                  className="rounded p-1 hover:bg-gray-700"
                >
                  {copied ? (
                    <Check className="h-3.5 w-3.5 text-green-400" />
                  ) : (
                    <Copy className="h-3.5 w-3.5 text-gray-500" />
                  )}
                </button>
                {isError && onRetry && (
                  <button
                    type="button"
                    onClick={onRetry}
                    className="rounded p-1 text-gray-500 hover:text-indigo-400 hover:bg-gray-700"
                    title="Retry"
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                  </button>
                )}
                {message.queryId && !isError && (
                  <>
                    <button
                      type="button"
                      onClick={() => handleFeedback(1)}
                      disabled={feedbackGiven !== null}
                      className={`rounded p-1 transition-colors ${
                        feedbackGiven === 1 ? 'text-green-400' : 'text-gray-500 hover:text-green-400'
                      }`}
                    >
                      <ThumbsUp className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleFeedback(-1)}
                      disabled={feedbackGiven !== null}
                      className={`rounded p-1 transition-colors ${
                        feedbackGiven === -1 ? 'text-red-400' : 'text-gray-500 hover:text-red-400'
                      }`}
                    >
                      <ThumbsDown className="h-3.5 w-3.5" />
                    </button>
                  </>
                )}
              </div>
            )}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
