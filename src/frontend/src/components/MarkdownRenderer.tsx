import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { Components } from 'react-markdown'

const components: Components = {
  code({ className, children, ...props }) {
    const isInline = !className
    if (isInline) {
      return (
        <code className="rounded bg-gray-700/60 px-1 py-0.5 text-sm text-indigo-300" {...props}>
          {children}
        </code>
      )
    }
    return (
      <pre className="my-2 overflow-x-auto rounded-lg bg-gray-900 p-3 text-sm">
        <code className={className} {...props}>
          {children}
        </code>
      </pre>
    )
  },
  a({ href, children }) {
    return (
      <a href={href} target="_blank" rel="noopener noreferrer" className="text-indigo-400 underline hover:text-indigo-300">
        {children}
      </a>
    )
  },
  ul({ children }) {
    return <ul className="list-disc pl-5 space-y-1">{children}</ul>
  },
  ol({ children }) {
    return <ol className="list-decimal pl-5 space-y-1">{children}</ol>
  },
  blockquote({ children }) {
    return <blockquote className="border-l-4 border-indigo-500 pl-3 italic text-gray-400">{children}</blockquote>
  },
  table({ children }) {
    return (
      <div className="my-2 overflow-x-auto">
        <table className="min-w-full divide-y divide-gray-700 text-sm">{children}</table>
      </div>
    )
  },
  th({ children }) {
    return <th className="bg-gray-800 px-3 py-2 text-left font-medium">{children}</th>
  },
  td({ children }) {
    return <td className="px-3 py-2">{children}</td>
  },
}

export default function MarkdownRenderer({ content }: { content: string }) {
  return (
    <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
      {content}
    </ReactMarkdown>
  )
}
