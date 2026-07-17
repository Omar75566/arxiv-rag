import { FileText, MessageSquare, Trash2 } from 'lucide-react'

type Tab = 'chat' | 'papers'

interface SidebarProps {
  activeTab: Tab
  onTabChange: (tab: Tab) => void
  onClear?: () => void
  showClear?: boolean
  agentMode: boolean
  onToggleAgentMode: () => void
}

export default function Sidebar({ activeTab, onTabChange, onClear, showClear, agentMode, onToggleAgentMode }: SidebarProps) {
  return (
    <header className="flex h-16 shrink-0 items-center justify-between border-b border-gray-800/50 bg-gray-950 px-4 lg:px-6">
      <div className="flex items-center gap-2">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-500 to-purple-600">
          <MessageSquare className="h-4 w-4 text-white" />
        </div>
        <div>
          <h1 className="text-sm font-semibold text-gray-100">ArXiv RAG</h1>
          <p className="text-[10px] text-gray-500">AI Research Assistant</p>
        </div>
      </div>

      <nav className="flex items-center gap-1">
        <button
          onClick={() => onTabChange('chat')}
          className={`rounded-xl px-3 py-2 text-sm font-medium transition-colors ${
            activeTab === 'chat'
              ? 'bg-indigo-600/20 text-indigo-300'
              : 'text-gray-400 hover:bg-gray-800/50 hover:text-gray-200'
          }`}
          aria-current={activeTab === 'chat' ? 'page' : undefined}
        >
          Chat
        </button>
        <button
          onClick={() => onTabChange('papers')}
          className={`rounded-xl px-3 py-2 text-sm font-medium transition-colors ${
            activeTab === 'papers'
              ? 'bg-indigo-600/20 text-indigo-300'
              : 'text-gray-400 hover:bg-gray-800/50 hover:text-gray-200'
          }`}
          aria-current={activeTab === 'papers' ? 'page' : undefined}
        >
          Papers
        </button>
      </nav>

      <div className="flex items-center gap-2">
        {showClear && onClear && (
          <button
            type="button"
            onClick={onClear}
            className="rounded p-1.5 text-gray-500 transition-colors hover:bg-gray-800 hover:text-gray-300"
            title="Clear conversation"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        )}
        <label className="flex cursor-pointer items-center gap-1.5 select-none">
          <span className="text-xs text-gray-400">Agent</span>
          <div className={`relative h-4 w-8 rounded-full transition-colors ${
            agentMode ? 'bg-indigo-500' : 'bg-gray-600'
          }`}>
            <div className={`absolute left-0.5 top-0.5 h-3 w-3 rounded-full bg-white transition-transform ${
              agentMode ? 'translate-x-4' : 'translate-x-0'
            }`} />
            <input type="checkbox" className="sr-only" checked={agentMode} onChange={onToggleAgentMode} />
          </div>
        </label>
        <span className="rounded-full border border-gray-700/50 bg-gray-800/50 px-2.5 py-0.5 text-[10px] text-gray-500">
          Local LLM
        </span>
      </div>
    </header>
  )
}
