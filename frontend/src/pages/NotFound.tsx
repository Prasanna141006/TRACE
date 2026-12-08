import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router-dom'

export function NotFound() {
  return (
    <>
      <h1 className="mb-5 text-3xl font-semibold tracking-tight">Page not found</h1>
      <Link className="action" to="/"><ArrowLeft size={16} aria-hidden="true" /> Back to overview</Link>
    </>
  )
}
