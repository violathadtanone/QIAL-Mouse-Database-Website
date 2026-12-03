import { Link } from 'react-router-dom'
import { StudyCards } from '../components/StudyCards'
import { Icon } from '../components/Icon'

export function Studies() {
  return (
    <>
      <section className="page-intro">
        <div className="container">
          <span className="eyebrow">RESEARCH STUDIES</span>
          <h1>Research Studies</h1>
          <p>
            Study collections recorded in the QIAL database, with live counts of
            associated animal records. Data availability differs between
            collections.
          </p>
        </div>
      </section>
      <section className="section page-content">
        <div className="container">
          <StudyCards overview />
          <div className="informational-panel">
            <span className="icon-tile">
              <Icon name="search" />
            </span>
            <div>
              <h2>Animal records and filters</h2>
              <p>
                Counts reflect recorded study membership. Animal-ID search and
                combined filters are planned for the Research Data Explorer.
              </p>
              <Link className="text-link" to="/explore">
                Research Data Explorer <Icon name="arrow" />
              </Link>
            </div>
          </div>
        </div>
      </section>
    </>
  )
}
