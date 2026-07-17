import { useState, useEffect, useRef } from 'react'
import { Loader2, Search, X, AlertCircle, CheckCircle, Download, AlertTriangle } from 'lucide-react'
import { ingestPaperApi, ingestStatusApi } from '../api'
import type { JobStatusResponse } from '../api'

interface IngestFormProps {
  onClose: () => void
  onSuccess: () => void
}

export default function IngestForm({ onClose, onSuccess }: IngestFormProps) {
  const [query, setQuery] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [status, setStatus] = useState<'idle' | 'polling' | 'success' | 'error'>('idle')
  const [jobId, setJobId] = useState<string | null>(null)
  const [progress, setProgress] = useState<string>('')
  const [error, setError] = useState<string | null>(null)
  const [papersProcessed, setPapersProcessed] = useState(0)
  const [totalChunks, setTotalChunks] = useState(0)
  const pollIntervalRef = useRef<number | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    inputRef.current?.focus()
  }, [])

  useEffect(() => {
    function handleEscape(e: KeyboardEvent) {
      if (e.key === 'Escape' && status !== 'polling') {
        onClose()
      }
    }
    document.addEventListener('keydown', handleEscape)
    return () => document.removeEventListener('keydown', handleEscape)
  }, [onClose, status])

  useEffect(() => {
    return () => {
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current)
      }
    }
  }, [])

  const startPolling = (id: string) => {
    setJobId(id)
    setStatus('polling')
    setProgress('Searching papers...')

    const poll = async () => {
      try {
        const res: JobStatusResponse = await ingestStatusApi(id)
        setPapersProcessed(res.papers_processed)
        setTotalChunks(res.total_chunks)

        if (res.status === 'running') {
          setProgress(`Processing... ${res.papers_processed} paper(s) done, ${res.total_chunks} chunks`)
        } else if (res.status === 'completed') {
          clearInterval(pollIntervalRef.current!)
          pollIntervalRef.current = null
          setStatus('success')
          setProgress(`Done! ${res.papers_processed} paper(s), ${res.total_chunks} chunks`)
          setTimeout(() => {
            onSuccess()
            onClose()
          }, 1500)
        } else if (res.status === 'failed') {
          clearInterval(pollIntervalRef.current!)
          pollIntervalRef.current = null
          setStatus('error')
          setError(res.error || 'Ingestion failed')
        }
      } catch {
        clearInterval(pollIntervalRef.current!)
        pollIntervalRef.current = null
        setStatus('error')
        setError('Failed to check status')
      }
    }

    pollIntervalRef.current = window.setInterval(poll, 2000)
    poll() // initial check
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!query.trim() || submitting) return

    setSubmitting(true)
    setError(null)
    setStatus('polling')
    setProgress('Starting ingestion...')

    try {
      const res = await ingestPaperApi({ query: query.trim(), max_results: 5 })
      startPolling(res.job_id)
    } catch (err) {
      setSubmitting(false)
      setStatus('error')
      setError(err instanceof Error ? err.message : 'Failed to start ingestion')
    }
  }

  const getStatusIcon = () => {
    switch (status) {
      case 'polling':
        return <Loader2 className="h-5 w-5 animate-spin text-indigo-400" />
      case 'success':
        return <CheckCircle className="h-5 w-5 text-green-400" />
      case 'error':
        return <AlertCircle className="h-5 w-5 text-red-400" />
      default:
        return <Download className="h-5 w-5 text-indigo-400" />
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
      <div className="w-full max-w-md rounded-2xl bg-gray-900 border border-gray-800 shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between border-b border-gray-800 px-5 py-4">
          <h2 className="text-lg font-semibold text-gray-100">Add Papers</h2>
          <button
            onClick={onClose}
            disabled={status === 'polling'}
            className="rounded p-1 text-gray-500 transition-colors hover:bg-gray-800 hover:text-gray-300 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          <div>
            <label htmlFor="ingest-query" className="block text-sm font-medium text-gray-300 mb-2">
              arXiv ID or Search Query
            </label>
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-5 w-5 text-gray-500" />
              <input
                ref={inputRef}
                id="ingest-query"
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="2301.12345 or 'transformer attention'"
                disabled={submitting || status === 'polling'}
                className="w-full pl-10 pr-4 py-3 rounded-xl border border-gray-700 bg-gray-800/50 text-gray-100 placeholder-gray-500 outline-none transition-colors focus:border-indigo-500/50 focus:ring-1 focus:ring-indigo-500/20 disabled:opacity-50 disabled:cursor-not-allowed"
              />
            </div>
            <p className="mt-1.5 text-[11px] text-gray-500">
              Enter an arXiv ID (e.g., 2301.12345) or a search query to find and ingest papers.
            </p>
          </div>

          <div className={`rounded-xl p-4 transition-colors ${
            status === 'polling' ? 'bg-indigo-900/20 border border-indigo-800/30' :
            status === 'success' ? 'bg-green-900/20 border border-green-800/30' :
            status === 'error' ? 'bg-red-900/20 border border-red-800/30' :
            'bg-gray-800/30 border border-gray-700/50'
          }`}>
            <div className="flex items-center gap-3">
              {getStatusIcon()}
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-gray-100">
                  {status === 'polling' && 'Ingesting papers...'}
                  {status === 'success' && 'Ingestion complete!'}
                  {status === 'error' && 'Ingestion failed'}
                  {status === 'idle' && 'Ready to ingest'}
                </p>
                <p className="mt-0.5 text-[11px] text-gray-400 truncate">{progress}</p>
              </div>
            </div>
            {totalChunks > 0 && (
              <div className="mt-3 h-2 bg-gray-800 rounded-full overflow-hidden">
                <div
                  className="h-full bg-indigo-500 transition-all duration-300"
                  style={{ width: `${Math.min(papersProcessed / 5, 1) * 100}%` }}
                />
              </div>
            )}
          </div>

          {error && (
            <div className="rounded-xl bg-red-900/20 border border-red-800/30 p-3">
              <div className="flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-red-400 shrink-0" />
                <p className="text-sm text-red-300">{error}</p>
              </div>
            </div>
          )}

          <div className="flex gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              disabled={status === 'polling'}
              className="flex-1 rounded-xl border border-gray-700 bg-gray-800/50 py-3 text-sm font-medium text-gray-300 transition-colors hover:bg-gray-800 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting || status === 'polling' || !query.trim()}
              className="flex-1 rounded-xl bg-indigo-600 py-3 text-sm font-medium text-white transition-colors hover:bg-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {submitting || status === 'polling' ? (
                <span className="flex items-center justify-center gap-2">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Ingesting...
                </span>
              ) : (
                'Start Ingestion'
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}