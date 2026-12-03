import {
  researchTerminology,
  type ResearchTerm,
} from '../data/researchTerminology'

export function ResearchTerms({
  terms,
  title = 'Research terminology',
}: {
  terms: ResearchTerm[]
  title?: string
}) {
  return (
    <details className="research-terms">
      <summary>{title}</summary>
      <dl>
        {terms.map((term) => {
          const definition = researchTerminology[term]
          return (
            <div key={term}>
              <dt>{definition.label}</dt>
              <dd>
                <p>{definition.description}</p>
                <a href={definition.source} target="_blank" rel="noreferrer">
                  Reference{' '}
                  <span className="sr-only">for {definition.label}</span>
                  <span aria-hidden="true"> ↗</span>
                </a>
              </dd>
            </div>
          )
        })}
      </dl>
    </details>
  )
}
