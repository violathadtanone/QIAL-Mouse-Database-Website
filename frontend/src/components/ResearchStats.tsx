import { useOverview } from '../data/researchQueries'
import { DataError, Skeleton } from './DataStates'
import { Icon } from './Icon'

export function ResearchStats() {
  const query = useOverview()
  if (query.isError)
    return (
      <div className="container stats-error">
        <DataError
          message={query.error.message}
          onRetry={() => void query.refetch()}
        />
      </div>
    )
  const stats = [
    ['Animal records', query.data?.animalCount, 'dna'],
    ['Imaging records', query.data?.imageCount, 'layers'],
    ['Animals with imaging', query.data?.imagedAnimalCount, 'brain'],
  ] as const
  return (
    <section
      className="stats-section"
      aria-label="Research at a glance"
      aria-busy={query.isPending}
    >
      <div className="container stats-inner">
        <div className="stats-intro">
          <span className="live-dot" /> Available data
          <br />
          <strong>Live record counts</strong>
        </div>
        <div className="stats-grid">
          {stats.map(([label, count, icon]) => (
            <div className="stat" key={label}>
              <Icon name={icon} />
              <strong>
                {count === undefined ? (
                  <Skeleton />
                ) : (
                  count.toLocaleString('en-US')
                )}
              </strong>
              <span>{label}</span>
            </div>
          ))}
        </div>
      </div>
      <span className="sr-only" role="status">
        {query.isPending
          ? 'Loading live research statistics'
          : 'Live research statistics loaded'}
      </span>
    </section>
  )
}
