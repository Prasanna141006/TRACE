import { useEffect, useState } from 'react'

export function useObjectUrl(blob: Blob | null) {
  const [preview, setPreview] = useState<{ blob: Blob; url: string } | null>(null)

  useEffect(() => {
    if (!blob) return
    const url = URL.createObjectURL(blob)
    setPreview({ blob, url })
    return () => URL.revokeObjectURL(url)
  }, [blob])

  return preview?.blob === blob ? preview.url : null
}
