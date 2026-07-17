import { useState, useEffect } from 'react'
import { FileText, X } from 'lucide-react'
import type { Citation } from '../api'

interface Props {
  citation: Citation
  index: number
}

export default function CitationCard({ citation, index }: Props) {
  const [open, setOpen] = useState(false)

  useEffect(() => {
    if (!open) return
    function handleEscape(e: KeyboardEvent) {
      if (e.key === 'Escape') setOpen(false)
    }
    document.addEventListener('keydown', handleEscape)
    return () => document.removeEventListener('keydown', handleEscape)
  }, [open])

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="inline-flex items-center gap-1 rounded-md border border-gray-600/50 bg-gray-700/40 px-2 py-0.5 text-xs text-gray-400 transition-colors hover:border-indigo-500/50 hover:text-indigo-300"
      >
        <FileText className="h-3 w-3" />
        <span>[{index + 1}]</span>
        {citation.heading && <span className="max-w-24 truncate">{citation.heading}</span>}
      </button>

      {open && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm"
          onClick={() => setOpen(false)}
        >
          <div
            className="mx-4 max-w-lg rounded-xl border border-gray-700 bg-gray-900 p-5 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-3 flex items-center justify-between">
              <span className="text-sm font-medium text-indigo-400">
                [{index + 1}] {citation.heading ?? 'Untitled'}
              </span>
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="rounded p-1 hover:bg-gray-800"
              aria-label="Close citation"
            >
              <X className="h-4 w-4 text-gray-400" />
            </button>
          </div>
          {citation.source && (
            <p className="mb-1 text-xs text-gray-500">
              Source: {citation.source}{citation.page ? `, p.${citation.page}` : ''}
            </p>
          )}
          <div className="max-h-60 overflow-y-auto">
            <p className="text-sm leading-relaxed text-gray-300">{citation.text}</p>
          </div>
          </div>
        </div>
      )}
    </>
  )
}
