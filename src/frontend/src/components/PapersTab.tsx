import { useState, useEffect, useCallback } from 'react'
import { Plus, Loader2, Search, AlertTriangle } from 'lucide-react'
import { listPapersApi, deletePaperApi, ingestPaperApi, ingestStatusApi } from '../api'
import type { PaperInfo, JobStatusResponse } from '../api'
import PaperRow from './PaperRow'
import IngestForm from './IngestForm'

export default function PapersTab() {
  const [papers, setPapers] = useState<PaperInfo[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [showIngest, setShowIngest] = useState(false)
  const [deletingId, setDeletingId] = useState<string | null>(null)

  const fetchPapers = useCallback(async () => {
    try {
      setLoading(true)
      setError(null)
      const data = await listPapersApi()
      setPapers(data)
    } catch {
      setError('Failed to load papers')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchPapers()
  }, [fetchPapers])

  const handleDelete = async (arxivId: string) => {
    if (!confirm(`Delete paper ${arxivId} and all its chunks?`)) return
    setDeletingId(arxivId)
    try {
      await deletePaperApi(arxivId)
      setPapers((prev) => prev.filter((p) => p.arxiv_id !== arxivId))
    } catch {
      setError('Failed to delete paper')
    } finally {
      setDeletingId(null)
    }
  }

  const handleIngestSuccess = () => {
    setShowIngest(false)
    fetchPapers()
  }

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-indigo-400" />
      </div>
    )
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center justify-between border-b border-gray-800/50 px-4">
        <div>
          <h1 className="text-xl font-semibold text-gray-100">Papers</h1>
          <p className="text-sm text-gray-500">{papers.length} paper{papers.length !== 1 ? 's' : ''} ingested</p>
        </div>
        <button
          onClick={() => setShowIngest(true)}
          className="flex h-10 items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-indigo-500"
        >
          <Plus className="h-4 w-4" />
          Add Paper
        </button>
      </div>

      {error && (
        <div className="m-4 rounded-lg bg-red-900/20 border border-red-800/30 p-4">
          <div className="flex items-center gap-2 text-red-300">
            <AlertTriangle className="h-5 w-5 shrink-0" />
            <span>{error}</span>
            <button
              onClick={fetchPapers}
              className="ml-auto rounded px-3 py-1 text-xs font-medium bg-red-600/20 hover:bg-red-600/30"
            >
              Retry
            </button>
          </div>
        </div>
      )}

      <div className="flex-1 overflow-y-auto p-4">
        {papers.length === 0 ? (
          <div className="flex h-[400px] flex-col items-center justify-center gap-4 text-gray-500">
            <Search className="h-12 w-12 text-gray-700" />
            <div className="text-center">
              <p className="text-lg font-medium text-gray-400">No papers yet</p>
              <p className="text-sm">Click "Add Paper" to ingest your first paper</p>
            </div>
          </div>
        ) : (
          <div className="space-y-3">
            {papers.map((paper) => (
              <PaperRow
                key={paper.arxiv_id}
                paper={paper}
                onDelete={handleDelete}
                isDeleting={deletingId === paper.arxiv_id}
              />
            ))}
          </div>
        )}

      {showIngest && (
        <IngestForm
          onClose={() => setShowIngest(false)}
          onSuccess={handleIngestSuccess}
        />
      )}
      </div>
    </div>
  )
}