import { useSearchParams } from 'react-router-dom'

interface ResultPaginationProps {
  total: number
  page: number
  size: number
  label?: string
  onPageChange?: (page: number) => void
}

export function ResultPagination({
  total,
  page,
  size,
  label = 'Result pages',
  onPageChange,
}: ResultPaginationProps) {
  const [params, setParams] = useSearchParams()
  const pages = Math.max(1, Math.ceil(total / size))
  const range = total
    ? `Showing ${(page - 1) * size + 1}–${Math.min(page * size, total)} of ${total.toLocaleString('en-US')} records`
    : 'No records to display'

  function move(nextPage: number) {
    if (onPageChange) {
      onPageChange(nextPage)
      return
    }
    const next = new URLSearchParams(params)
    next.set('page', String(nextPage))
    setParams(next)
    document.getElementById('result-heading')?.scrollIntoView({ block: 'start' })
  }

  return (
    <nav className="result-pagination" aria-label={label}>
      <span className="result-pagination-range" aria-live="polite">
        {range}
      </span>
      <div className="result-pagination-controls">
        <button
          className="button button-outline"
          disabled={page <= 1}
          aria-label="Previous page"
          onClick={() => move(page - 1)}
        >
          Previous
        </button>
        <span className="result-pagination-page" aria-current="page">
          Page {page} of {pages}
        </span>
        <button
          className="button button-outline"
          disabled={page >= pages}
          aria-label="Next page"
          onClick={() => move(page + 1)}
        >
          Next
        </button>
      </div>
    </nav>
  )
}
