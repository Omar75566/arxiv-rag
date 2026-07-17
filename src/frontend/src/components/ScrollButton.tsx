import { useEffect, useState } from 'react'
import { ChevronDown } from 'lucide-react'

interface Props {
  containerRef: React.RefObject<HTMLDivElement | null>
  onScrollToBottom: () => void
}

export default function ScrollButton({ containerRef, onScrollToBottom }: Props) {
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    const el = containerRef.current
    if (!el) return

    const handler = () => {
      const threshold = 200
      const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < threshold
      setVisible(!atBottom)
    }

    el.addEventListener('scroll', handler)
    return () => el.removeEventListener('scroll', handler)
  }, [containerRef])

  if (!visible) return null

  return (
    <button
      type="button"
      onClick={onScrollToBottom}
      className="fixed bottom-28 left-1/2 -translate-x-1/2 z-50 rounded-full border border-gray-700 bg-gray-900 p-2 shadow-lg transition-all hover:border-indigo-500 hover:bg-gray-800"
    >
      <ChevronDown className="h-4 w-4 text-gray-300" />
    </button>
  )
}
