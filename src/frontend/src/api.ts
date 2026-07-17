export interface Citation {
  source: string | null
  page: number | null
  heading: string | null
  text: string
}

export interface AgentReasoningEntry {
  agent: string
  content: string
}

export interface QueryResponse {
  answer: string
  citations: Citation[]
  query_id: string
  agent_reasoning?: AgentReasoningEntry[]
}

export interface QueryRequest {
  query: string
  top_k: number
  stream?: boolean
  agent_mode?: boolean
  show_agent_reasoning?: boolean
}

export interface FeedbackRequest {
  query_id: string
  rating: number
  query: string
  answer: string
}

export interface PaperInfo {
  arxiv_id: string
  title: string | null
  authors: string[] | null
  categories: string[] | null
  published: string | null
  pdf_url: string | null
  summary: string | null
  chunk_count: number
}

export interface PapersResponse {
  papers: PaperInfo[]
  total: number
}

export interface IngestRequest {
  query: string
  max_results: number
}

export interface IngestResponse {
  job_id: string
}

export interface JobStatusResponse {
  job_id: string
  status: string
  papers_processed: number
  total_chunks: number
  error: string | null
}

export async function listPapersApi(): Promise<PaperInfo[]> {
  const res = await fetch('/api/v1/papers', {
    method: 'GET',
    headers: { 'Content-Type': 'application/json' },
  })
  if (!res.ok) {
    throw new Error('Failed to fetch papers')
  }
  const data: PapersResponse = await res.json()
  return data.papers
}

export async function deletePaperApi(arxiv_id: string): Promise<void> {
  const res = await fetch(`/api/v1/papers/${arxiv_id}`, {
    method: 'DELETE',
    headers: { 'Content-Type': 'application/json' },
  })
  if (!res.ok) {
    throw new Error('Failed to delete paper')
  }
}

export async function ingestPaperApi(req: IngestRequest): Promise<IngestResponse> {
  const res = await fetch('/api/v1/ingest', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  })
  if (!res.ok) {
    throw new Error('Failed to start ingestion')
  }
  return res.json()
}

export async function ingestStatusApi(jobId: string): Promise<JobStatusResponse> {
  const res = await fetch(`/api/v1/ingest/status/${jobId}`, {
    method: 'GET',
    headers: { 'Content-Type': 'application/json' },
  })
  if (!res.ok) {
    throw new Error('Failed to fetch ingestion status')
  }
  return res.json()
}

export async function queryApi(req: QueryRequest): Promise<QueryResponse> {
  const res = await fetch('/api/v1/query', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...req, stream: false }),
  })
  if (!res.ok) {
    let errorMsg = 'Query failed'
    try {
      const body = await res.json()
      errorMsg = body.detail ?? body.signal ?? errorMsg
    } catch {
      errorMsg = `HTTP ${res.status}: ${res.statusText}`
    }
    throw new Error(errorMsg)
  }
  return res.json()
}

export async function feedbackApi(req: FeedbackRequest): Promise<void> {
  const res = await fetch('/api/v1/feedback', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  })
  if (!res.ok) {
    console.error('Feedback submission failed:', res.status, res.statusText)
  }
}

interface StreamCallbacks {
  onMeta: (query_id: string) => void
  onToken: (token: string) => void
  onAgentReasoning?: (agent: string, content: string) => void
  onDone: (citations: Citation[], query_id: string, agent_reasoning?: AgentReasoningEntry[]) => void
  onError: (message: string) => void
}

export async function queryStream(
  req: QueryRequest,
  callbacks: StreamCallbacks,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch('/api/v1/query', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...req, stream: true }),
    signal,
  })

  if (!res.ok) {
    let errorMsg = 'Query failed'
    try {
      const body = await res.json()
      errorMsg = body.detail ?? body.signal ?? errorMsg
    } catch {
      errorMsg = `HTTP ${res.status}: ${res.statusText}`
    }
    callbacks.onError(errorMsg)
    return
  }

  const reader = res.body?.getReader()
  if (!reader) {
    callbacks.onError('No response body')
    return
  }

  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break

    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop() ?? ''

    for (const line of lines) {
      if (!line.trim()) continue
      try {
        const data = JSON.parse(line)
        if (data.type === 'meta') {
          callbacks.onMeta(data.query_id)
        } else if (data.type === 'token') {
          callbacks.onToken(data.content)
        } else if (data.type === 'agent_reasoning') {
          callbacks.onAgentReasoning?.(data.agent, data.content)
        } else if (data.type === 'done') {
          callbacks.onDone(data.citations ?? [], data.query_id, data.agent_reasoning)
        } else if (data.type === 'error') {
          callbacks.onError(data.message ?? data.content ?? 'Unknown error')
        }
      } catch {
        // skip malformed lines
      }
    }
  }
}
