import { Link } from 'react-router-dom'
import { Icon } from '../components/Icon'

export function Assistant() {
  return (
    <section className="section assistant-page">
      <div className="container">
        <span className="assistant-page-icon">
          <Icon name="sparkle" width="38" height="38" />
        </span>
        <span className="planned-badge">
          PLANNED FEATURE · NOT YET AVAILABLE
        </span>
        <h1>AI Research Assistant</h1>
        <p className="assistant-lead">
          A future research assistant will help you find relevant mice and MRI
          scans using everyday language.
        </p>
        <div className="question-examples">
          <span className="eyebrow">QUESTIONS IT WILL HELP EXPLORE</span>
          <blockquote>
            “Find mice that have both imaging and behavioral data.”
          </blockquote>
          <blockquote>
            “Show me female mice with the APOE44 genotype.”
          </blockquote>
          <blockquote>
            “Where can I find the MRI scans associated with these mice?”
          </blockquote>
        </div>
        <p className="assistant-explanation">
          Planned results include matching mouse records, MRI previews, and
          links to visualization and downloads. Queries will preserve
          distinctions such as APOE44 and APOE44HN. It is not available in this
          preview.
        </p>
        <Link className="button button-primary" to="/studies">
          Explore research studies <Icon name="arrow" />
        </Link>
      </div>
    </section>
  )
}
