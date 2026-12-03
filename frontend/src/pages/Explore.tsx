import { Link } from 'react-router-dom'
import { Icon } from '../components/Icon'
import { ResearchStats } from '../components/ResearchStats'
import { ResearchTerms } from '../components/ResearchTerms'

export function Explore() {
  return (
    <>
      <section className="page-intro">
        <div className="container">
          <span className="eyebrow">RESEARCH DATA ACCESS</span>
          <h1>Research Data Explorer</h1>
          <p>
            Review live study summaries and sample MRI previews. Searchable
            mouse records and combined filters are planned.
          </p>
        </div>
      </section>
      <ResearchStats />
      <section className="section">
        <div className="container">
          <div className="explore-grid">
            <Link to="/studies" className="explore-card">
              <span className="icon-tile">
                <Icon name="layers" />
              </span>
              <span className="eyebrow">STUDY COLLECTIONS</span>
              <h2>Research studies</h2>
              <p>
                Review registered studies and live counts of linked animals.
                Imaging availability differs; Cancer has no directly assigned
                imaging records in the recovered database.
              </p>
              <span className="text-link">
                Explore collections <Icon name="arrow" />
              </span>
            </Link>
            <Link to="/imaging" className="explore-card explore-card-imaging">
              <span className="icon-tile">
                <Icon name="brain" />
              </span>
              <span className="eyebrow">IMAGING DATA</span>
              <h2>MRI preview</h2>
              <p>
                View a scan from the QIAL collection and switch between stored
                slice previews.
              </p>
              <span className="text-link">
                View research imaging <Icon name="arrow" />
              </span>
            </Link>
          </div>
          <div className="next-step-panel">
            <span className="planned-badge">NEXT IN DEVELOPMENT</span>
            <h2>Planned search filters</h2>
            <p>
              Animal-ID search, combined genotype and lifestyle filters,
              individual mouse records, and scan visualization actions will
              follow this foundation preview.
            </p>
            <div className="feature-chips">
              <span>Animal ID</span>
              <span>Genotype</span>
              <span>Sex</span>
              <span>Diet</span>
              <span>Lifestyle</span>
              <span>Study</span>
            </div>
            <ResearchTerms terms={['genotype', 'apoe', 'mri']} />
          </div>
        </div>
      </section>
    </>
  )
}
