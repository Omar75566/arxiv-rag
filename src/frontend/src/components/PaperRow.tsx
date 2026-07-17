import { useState } from 'react'
import { Loader2, Users, Calendar, Tag, Download, ExternalLink, Trash2, FileText, ChevronDown, ChevronUp } from 'lucide-react'
import type { PaperInfo } from '../api'

interface PaperRowProps {
  paper: PaperInfo
  onDelete: (arxivId: string) => void
  isDeleting?: boolean
}

export default function PaperRow({ paper, onDelete, isDeleting }: PaperRowProps) {
  const [expanded, setExpanded] = useState(false)

  const formatDate = (dateStr: string | null) => {
    if (!dateStr) return 'Unknown'
    try {
      return new Date(dateStr).toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
      })
    } catch {
      return dateStr
    }
  }

  const formatAuthors = (authors: string[] | null) => {
    if (!authors || authors.length === 0) return 'Unknown'
    if (authors.length <= 2) return authors.join(', ')
    return `${authors[0]}, ${authors[1]} et al.`
  }

  const formatCategories = (cats: string[] | null) => {
    if (!cats || cats.length === 0) return []
    return cats.slice(0, 3)
  }

  return (
    <div className="group rounded-xl border border-gray-800/50 bg-gray-900/50 transition-colors hover:border-gray-700/50">
      <div className="p-4">
        <div className="flex items-start gap-4">
          <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg bg-indigo-600/20">
            <FileText className="h-6 w-6 text-indigo-400" />
          </div>

          <div className="flex-1 min-w-0">
            <div className="flex items-start justify-between gap-4">
              <div className="min-w-0">
                <a
                  href={`https://arxiv.org/abs/${paper.arxiv_id}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-2 font-mono text-sm font-medium text-indigo-300 hover:text-indigo-200 truncate"
                >
                  {paper.arxiv_id}
                  <ExternalLink className="h-3 w-3" />
                </a>
                {paper.title && (
                  <h4 className="mt-1 line-clamp-2 text-sm font-medium text-gray-100">
                    {paper.title}
                  </h4>
                )}
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <button
                  onClick={() => setExpanded(!expanded)}
                  className="rounded p-1 text-gray-500 transition-colors hover:text-gray-300 hover:bg-gray-800"
                  title={expanded ? 'Collapse' : 'Expand'}
                >
                  {expanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                </button>
                <button
                  onClick={() => onDelete(paper.arxiv_id)}
                  disabled={isDeleting}
                  className="rounded p-1 text-gray-500 transition-colors hover:text-red-400 hover:bg-red-900/20 disabled:opacity-50"
                  title="Delete paper"
                  aria-label={`Delete paper ${paper.arxiv_id}`}
                >
                  {isDeleting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px] text-gray-400">
              {paper.authors && paper.authors.length > 0 && (
                <span className="flex items-center gap-1">
                  <Users className="h-3 w-3" />
                  {formatAuthors(paper.authors)}
                </span>
              )}
              {paper.published && (
                <span className="flex items-center gap-1">
                  <Calendar className="h-3 w-3" />
                  {formatDate(paper.published)}
                </span>
              )}
              {paper.chunk_count > 0 && (
                <span className="flex items-center gap-1 font-medium text-indigo-300">
                  <Tag className="h-3 w-3" />
                  {paper.chunk_count} chunk{paper.chunk_count !== 1 ? 's' : ''}
                </span>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {paper.pdf_url && (
              <a
                href={paper.pdf_url}
                target="_blank"
                rel="noopener noreferrer"
                className="rounded px-3 py-1.5 text-[11px] font-medium text-indigo-300 border border-indigo-600/30 hover:bg-indigo-600/10 hover:text-indigo-200 transition-colors"
              >
                View PDF
              </a>
            )}
          </div>
        </div>

        {expanded && paper.summary && (
          <div className="mt-4 rounded-lg bg-gray-800/50 p-3">
            <p className="text-[11px] text-gray-300 line-clamp-4">{paper.summary}</p>
          </div>
        )}

        {expanded && (paper.categories?.length || paper.authors?.length > 2) && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {formatCategories(paper.categories).map((cat, i) => (
              <span
                key={i}
                className="rounded px-2 py-0.5 text-[10px] font-medium bg-indigo-600/20 text-indigo-300"
              >
                {cat}
              </span>
            ))}
            {paper.categories && paper.categories.length > 3 && (
              <span className="rounded px-2 py-0.5 text-[10px] font-medium bg-gray-700 text-gray-400">
                +{paper.categories.length - 3} more
              </span>
            )}
          </div>
        )}
      </div>

      <div className="border-t border-gray-800/50 px-4 py-3 bg-gray-900/30 rounded-b-xl">
        <div className="flex items-center justify-end gap-2">
          {paper.pdf_url && (
            <a
              href={paper.pdf_url}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-1.5 rounded px-3 py-1.5 text-[11px] font-medium text-indigo-300 border border-indigo-600/30 hover:bg-indigo-600/10 hover:text-indigo-200 transition-colors"
            >
              <Download className="h-3 w-3" />
              PDF
            </a>
          )}
          <a
            href={`https://arxiv.org/abs/${paper.arxiv_id}`}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-1.5 rounded px-3 py-1.5 text-[11px] font-medium text-gray-400 border border-gray-700 hover:bg-gray-800 hover:text-gray-200 transition-colors"
          >
            <ExternalLink className="h-3 w-3" />
            arXiv
          </a>
        </div>
      </div>
    </div>
  )
}