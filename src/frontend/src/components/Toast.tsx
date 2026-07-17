import { useEffect } from 'react'
import { X, AlertCircle, CheckCircle } from 'lucide-react'

export interface ToastData {
  id: string
  type: 'error' | 'success'
  message: string
}

interface Props {
  toast: ToastData
  onDismiss: (id: string) => void
}

export default function Toast({ toast, onDismiss }: Props) {
  useEffect(() => {
    const timer = setTimeout(() => onDismiss(toast.id), 5000)
    return () => clearTimeout(timer)
  }, [toast.id, onDismiss])

  const isError = toast.type === 'error'

  return (
    <div
      className={`animate-in slide-in-from-right-4 flex items-start gap-2.5 rounded-xl border px-4 py-3 shadow-lg backdrop-blur-sm ${
        isError
          ? 'border-red-800/50 bg-red-950/90 text-red-200'
          : 'border-green-800/50 bg-green-950/90 text-green-200'
      }`}
    >
      {isError ? (
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
      ) : (
        <CheckCircle className="mt-0.5 h-4 w-4 shrink-0 text-green-400" />
      )}
      <p className="text-xs leading-relaxed">{toast.message}</p>
      <button
        type="button"
        onClick={() => onDismiss(toast.id)}
        className="ml-2 shrink-0 rounded p-0.5 opacity-60 hover:opacity-100"
      >
        <X className="h-3.5 w-3.5" />
      </button>
    </div>
  )
}
