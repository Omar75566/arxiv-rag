import { Sparkles, BookOpen, FlaskConical, Braces } from 'lucide-react'

const suggestions = [
  { icon: Braces, label: 'What is a transformer?', query: 'What is a transformer in deep learning?' },
  { icon: BookOpen, label: 'Explain attention', query: 'Explain the attention mechanism' },
  { icon: FlaskConical, label: 'What is RLHF?', query: 'What is reinforcement learning from human feedback?' },
  { icon: Sparkles, label: 'Chain-of-thought', query: 'What is chain-of-thought prompting?' },
]

interface Props {
  onSelect: (query: string) => void
}

export default function WelcomeScreen({ onSelect }: Props) {
  return (
    <div className="flex flex-col items-center justify-center flex-1 px-4 text-center">
      <div className="mb-6 flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-purple-600 shadow-lg shadow-indigo-500/20">
        <Sparkles className="h-8 w-8 text-white" />
      </div>
      <h2 className="mb-2 text-2xl font-semibold text-gray-100">
        ArXiv RAG Assistant
      </h2>
      <p className="mb-8 max-w-md text-sm text-gray-400">
        Ask questions about AI/ML research papers. Powered by local LLMs and vector search.
      </p>

      <div className="grid w-full max-w-lg grid-cols-2 gap-3">
        {suggestions.map((s) => (
          <button
            key={s.label}
            type="button"
            onClick={() => onSelect(s.query)}
            className="flex items-center gap-2.5 rounded-xl border border-gray-700/50 bg-gray-800/50 px-4 py-3 text-left text-sm text-gray-300 transition-all hover:border-indigo-500/50 hover:bg-gray-800 hover:text-gray-100"
          >
            <s.icon className="h-4 w-4 shrink-0 text-indigo-400" />
            <span>{s.label}</span>
          </button>
        ))}
      </div>
    </div>
  )
}
