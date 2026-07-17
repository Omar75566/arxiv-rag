import { useState } from 'react'
import { ChevronDown, ChevronRight, Brain, Search, Filter, CheckCircle, FileText } from 'lucide-react'

const AGENT_ICONS: Record<string, typeof Brain> = {
  supervisor: Brain,
  researcher: Search,
  analyst: Filter,
  critic: CheckCircle,
  generator: FileText,
}

const AGENT_COLORS: Record<string, string> = {
  supervisor: 'text-purple-400',
  researcher: 'text-blue-400',
  analyst: 'text-yellow-400',
  critic: 'text-green-400',
  generator: 'text-indigo-400',
}

interface TraceEntry {
  agent: string
  content: string
}

interface AgentTracePanelProps {
  entries: TraceEntry[]
}

export default function AgentTracePanel({ entries }: AgentTracePanelProps) {
  const [open, setOpen] = useState(false)

  if (!entries || entries.length === 0) return null

  return (
    <div className="mt-3 rounded-lg border border-gray-700/50 bg-gray-900/60">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className="flex w-full items-center gap-2 px-3 py-2 text-left text-xs text-gray-400 transition-colors hover:text-gray-300"
      >
        {open ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />}
        <Brain className="h-3 w-3" />
        <span className="font-medium">Agent Reasoning</span>
        <span className="ml-auto text-[10px] text-gray-600">{entries.length} steps</span>
      </button>
      {open && (
        <div className="space-y-1 border-t border-gray-700/50 px-3 py-2">
          {entries.map((entry, i) => {
            const Icon = AGENT_ICONS[entry.agent] ?? Brain
            const color = AGENT_COLORS[entry.agent] ?? 'text-gray-400'
            return (
              <div key={i} className="flex items-start gap-2 rounded px-2 py-1.5 text-xs hover:bg-gray-800/50">
                <Icon className={`mt-0.5 h-3 w-3 shrink-0 ${color}`} />
                <div className="min-w-0 flex-1">
                  <span className={`text-[10px] font-semibold uppercase ${color}`}>
                    {entry.agent}
                  </span>
                  <p className="mt-0.5 text-gray-400">{entry.content}</p>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
