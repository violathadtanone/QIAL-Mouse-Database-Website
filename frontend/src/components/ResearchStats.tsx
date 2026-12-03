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
    {
      id: 'animals',
      label: 'Animal records',
      count: query.data?.animalCount,
      detail: 'distinct animal IDs',
      icon: 'dna',
    },
    {
      id: 'selected-mri',
      label: 'Selected MRI records',
      count: query.data?.selectedMRIRecordCount,
      detail: query.data
        ? `Selected collection from ${query.data.imageCount.toLocaleString('en-US')} full-catalog image records`
        : 'Selected MRI collection',
      icon: 'layers',
    },
    {
      id: 'imaged-animals',
      label: 'Animals with imaging',
      count: query.data?.imagedAnimalCount,
      detail: 'Full research database; not only the selected MRI collection',
      icon: 'brain',
    },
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
          {stats.map(({ id, label, count, detail, icon }) => (
            <div className={`stat stat-${id}`} key={id}>
              <Icon name={icon} />
              <strong>
                {count === undefined ? (
                  <Skeleton />
                ) : (
                  count.toLocaleString('en-US')
                )}
              </strong>
              <span>{label}</span>
              <small>{detail}</small>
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
