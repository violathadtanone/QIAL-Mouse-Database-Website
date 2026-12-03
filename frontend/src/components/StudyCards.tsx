import { Link, useSearchParams } from 'react-router-dom'
import { useOverview, useShowcaseImages } from '../data/researchQueries'
import { SourceFigure } from './DatasetFigure'
import { DataError, Skeleton } from './DataStates'
import { Icon } from './Icon'

const descriptions: Record<
  string,
  {
    title: string
    text: string
    icon: 'brain' | 'activity' | 'dna'
    className: string
  }
> = {
  Alzheimers: {
    title: 'Alzheimer’s research',
    text: 'Mouse-model records associated with the Alzheimer’s disease research collection.',
    icon: 'brain',
    className: 'study-brain',
  },
  Cardiovascular: {
    title: 'Cardiovascular research',
    text: 'Recorded cardiovascular memberships overlap the Alzheimer’s collection. Membership alone does not establish a distinct biological cohort.',
    icon: 'activity',
    className: 'study-heart',
  },
  Cancer: {
    title: 'Cancer research',
    text: 'A registered study category. No existing linked animals or directly assigned imaging records are currently available.',
    icon: 'dna',
    className: 'study-cancer',
  },
}
export function StudyCards({ overview = false }: { overview?: boolean }) {
  const query = useOverview()
  const showcase = useShowcaseImages()
  const [params] = useSearchParams()
  if (query.isError)
    return (
      <DataError
        message={query.error.message}
        onRetry={() => void query.refetch()}
      />
    )
  if (query.isPending)
    return (
      <div
        className="study-grid"
        role="status"
        aria-label="Loading research studies"
      >
        {[1, 2, 3].map((i) => (
          <div className="study-card" key={i}>
            <Skeleton className="study-skeleton" />
            <Skeleton />
            <Skeleton />
          </div>
        ))}
      </div>
    )
  if (!query.data.studies.length)
    return (
      <div className="empty-state">
        <Icon name="layers" />
        <h3>No research studies are available yet.</h3>
        <p>Please check back as the collection develops.</p>
      </div>
    )
  const ordered = [...query.data.studies].sort(
    (a, b) =>
      ['Alzheimers', 'Cardiovascular', 'Cancer'].indexOf(a.study_name) -
      ['Alzheimers', 'Cardiovascular', 'Cancer'].indexOf(b.study_name),
  )
  return (
    <>
      <div className="study-grid">
        {ordered.map((study) => {
          const detail = descriptions[study.study_name] ?? {
            title: study.study_name,
            text: 'Explore the records associated with this research collection.',
            icon: 'layers' as const,
            className: 'study-brain',
          }
          const image =
            study.study_name === 'Alzheimers'
              ? showcase.data?.studyAlzheimer
              : study.study_name === 'Cardiovascular'
                ? showcase.data?.studyCardiovascular
                : undefined
          return (
            <article
              key={study.study_id}
              className={`study-card ${detail.className} ${params.get('study') === study.study_id ? 'study-selected' : ''}`}
            >
              {image && image.study_id === study.study_id && (
                <SourceFigure image={image} compact />
              )}
              <div className="study-card-top">
                <span className="study-icon">
                  <Icon name={detail.icon} width="27" height="27" />
                </span>
                <span className="collection-tag">RESEARCH COLLECTION</span>
              </div>
              <h3>{detail.title}</h3>
              <p>{detail.text}</p>
              <div className="study-card-bottom">
                <span>
                  <strong>{study.animalCount.toLocaleString('en-US')}</strong>{' '}
                  {study.animalCount === 1 ? 'linked animal' : 'linked animals'}
                </span>
                {overview ? (
                  <span className="study-status">
                    {study.animalCount
                      ? 'Records available'
                      : 'No linked records'}
                  </span>
                ) : (
                  <Link
                    aria-label={`View ${detail.title} overview`}
                    to={`/studies?study=${encodeURIComponent(study.study_id)}`}
                  >
                    <Icon name="arrow" />
                  </Link>
                )}
              </div>
            </article>
          )
        })}
      </div>
      {overview && (
        <div className="collection-note">
          <Icon name="layers" />
          <p>
            Counts reflect recorded study memberships. An animal can belong to
            more than one collection. Memberships without an existing animal are
            excluded. Image records have separate study assignments; these
            counts do not represent study-specific imaging availability.
          </p>
        </div>
      )}
    </>
  )
}
