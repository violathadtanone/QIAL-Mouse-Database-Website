export function DataError({
  message,
  onRetry,
}: {
  message?: string
  onRetry: () => void
}) {
  return (
    <div className="data-error" role="alert">
      <strong>Research data could not be loaded.</strong>
      <p>{message || 'Check your connection and try again.'}</p>
      <button className="text-button" onClick={onRetry}>
        Try again <span aria-hidden="true">↗</span>
      </button>
    </div>
  )
}
export function Skeleton({ className = '' }: { className?: string }) {
  return <span className={`skeleton ${className}`} aria-hidden="true" />
}
