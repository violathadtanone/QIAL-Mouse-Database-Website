import { Link, useSearchParams } from 'react-router-dom'
import { CatalogFilters } from '../components/CatalogFilters'
import { ResultPagination } from '../components/ResultPagination'
import { DataError } from '../components/DataStates'
import {
  filterAnimals,
  pageNumber,
  searchCriteria,
  sortAnimals,
  studyNames,
  useResearchCatalog,
  valueLabel,
} from '../data/researchCatalog'
import { downloadCsv } from '../utils/csvExport'
import { TableBrowser } from '../components/TableBrowser'
import {
  animalMRIAvailability,
  animalMRIAvailabilityLabel,
} from '../data/prototypeImaging'
import { QueryWorkbench } from '../components/QueryWorkbench'
import { PageHeaderIllustration } from '../components/PageHeaderIllustration'

export function Database() {
  const [params, setParams] = useSearchParams()
  const view = params.get('view') ?? 'animals'
  const tabs = (active: 'animals' | 'tables' | 'queries') => (
    <div
      className="database-tabs"
      role="tablist"
      aria-label="Database views"
    >
      <Link
        className={`database-tab${active === 'animals' ? ' is-active' : ''}`}
        to="/database"
        role="tab"
        aria-selected={active === 'animals'}
      >
        Animal Explorer
      </Link>
      <Link
        className={`database-tab${active === 'tables' ? ' is-active' : ''}`}
        to="/database?view=tables"
        role="tab"
        aria-selected={active === 'tables'}
      >
        Browse Tables
      </Link>
      <Link
        className={`database-tab${active === 'queries' ? ' is-active' : ''}`}
        to="/database?view=queries"
        role="tab"
        aria-selected={active === 'queries'}
      >
        Saved SQL Queries
      </Link>
    </div>
  )
  const query = useResearchCatalog(view !== 'tables' && view !== 'queries')

  if (view === 'tables') {
    return (
      <div className="database-page">
        <section className="catalog-intro container research-page-header">
          <span className="eyebrow">QIAL-DB · RESEARCH DATA PORTAL</span>
          <h1>Database</h1>
          <p>
            Browse recorded animal data or inspect reviewed public research
            tables.
          </p>
          {tabs('tables')}
          <PageHeaderIllustration variant="database" />
        </section>
        <section className="container catalog-content">
          <TableBrowser />
        </section>
      </div>
    )
  }

  if (view === 'queries') {
    return (
      <div className="database-page">
        <section className="catalog-intro container research-page-header">
          <span className="eyebrow">QIAL-DB · RESEARCH DATA PORTAL</span>
          <h1>Database</h1>
          <p>
            Inspect approved SQL templates and retrieve bounded, precomputed
            analysis results. This is not an unrestricted or live SQL editor.
          </p>
          {tabs('queries')}
          <PageHeaderIllustration variant="database" />
        </section>
        <section className="container catalog-content">
          <QueryWorkbench />
        </section>
      </div>
    )
  }

  if (query.isPending) {
    return (
      <div className="database-page">
        <section className="section container" role="status">
          <h1>Database</h1>
          <p>Loading the complete animal and imaging metadata…</p>
        </section>
      </div>
    )
  }
  if (query.isError) {
    return (
      <div className="database-page">
        <section className="section container">
          <h1>Database</h1>
          <DataError
            message={query.error.message}
            onRetry={() => void query.refetch()}
          />
        </section>
      </div>
    )
  }

  const catalog = query.data
  const matches = sortAnimals(
    filterAnimals(catalog, searchCriteria(params)),
    params.get('sort') ?? 'animal_id-asc',
  )
  const size = 25
  const page = pageNumber(params, matches.length, size)
  const imageCounts = new Map<string, number>()
  for (const image of catalog.images) {
    if (image.animal_id) {
      imageCounts.set(
        image.animal_id,
        (imageCounts.get(image.animal_id) ?? 0) + 1,
      )
    }
  }
  return (
    <div className="database-page">
      <section className="catalog-intro container research-page-header">
        <span className="eyebrow">QIAL-DB · RESEARCH DATA PORTAL</span>
        <h1>Database</h1>
        <p>
          Search recorded characteristics and access associated imaging and
          research measurements.
        </p>
        {tabs('animals')}
        <PageHeaderIllustration variant="database" />
      </section>
      <section className="container catalog-content">
        <CatalogFilters catalog={catalog} />
        <div className="results-toolbar">
          <h2 id="result-heading" tabIndex={-1} aria-live="polite">
            {matches.length.toLocaleString('en-US')} matching animals
          </h2>
          <div className="toolbar-actions">
            <label>
              Sort by
              <select
                aria-label="Sort animals"
                value={params.get('sort') ?? 'animal_id-asc'}
                onChange={(event) => {
                  const next = new URLSearchParams(params)
                  next.set('sort', event.target.value)
                  next.delete('page')
                  setParams(next)
                }}
              >
                {[
                  ['animal_id-asc', 'Animal ID (ascending)'],
                  ['animal_id-desc', 'Animal ID (descending)'],
                  ['genotype-asc', 'Genotype'],
                  ['sex-asc', 'Sex'],
                  ['diet-asc', 'Diet'],
                  ['lifestyle-asc', 'Lifestyle'],
                ].map(([value, label]) => (
                  <option value={value} key={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <button
              className="button button-outline"
              disabled={!matches.length || matches.length > 5000}
              onClick={() =>
                downloadCsv(
                  matches.map((animal) => ({
                    ...animal,
                    recorded_studies: studyNames(
                      catalog,
                      animal.animal_id,
                    ).join('; '),
                    imaging_records: imageCounts.get(animal.animal_id) ?? 0,
                  })),
                  [
                    'animal_id',
                    'genotype',
                    'sex',
                    'diet',
                    'lifestyle',
                    'recorded_studies',
                    'imaging_records',
                  ],
                  'qial-animal-records.csv',
                )
              }
            >
              Export matching CSV
            </button>
          </div>
        </div>
        {!matches.length ? (
          <div className="empty-state">
            <h3>No matching animals</h3>
            <p>Remove a filter or try another animal identifier.</p>
          </div>
        ) : (
          <div
            className="table-scroll"
            role="region"
            aria-label="Animal results table"
            tabIndex={0}
          >
            <table className="research-table">
              <thead>
                <tr>
                  {[
                    'Animal ID',
                    'Genotype',
                    'Sex',
                    'Diet',
                    'Lifestyle',
                    'Recorded studies',
                    'MRI availability',
                    'Record',
                  ].map((label) => (
                    <th scope="col" key={label}>
                      {label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {matches
                  .slice((page - 1) * size, page * size)
                  .map((animal) => {
                    const availability = animalMRIAvailability(
                      catalog.images,
                      animal.animal_id,
                    )
                    const studies = studyNames(catalog, animal.animal_id)
                    return (
                      <tr key={animal.animal_id}>
                        <th scope="row">
                          <Link
                            to={`/animals/${encodeURIComponent(animal.animal_id)}`}
                          >
                            {animal.animal_id}
                          </Link>
                        </th>
                        {(
                          ['genotype', 'sex', 'diet', 'lifestyle'] as const
                        ).map((key) => (
                          <td key={key}>{valueLabel(animal[key])}</td>
                        ))}
                        <td>{studies.length ? studies.join(' · ') : 'Not recorded'}</td>
                        <td>
                          {availability === 'not-available' ? (
                            animalMRIAvailabilityLabel(availability)
                          ) : (
                            <Link
                              to={`/animals/${encodeURIComponent(animal.animal_id)}#scans`}
                            >
                              {animalMRIAvailabilityLabel(availability)}
                            </Link>
                          )}
                        </td>
                        <td>
                          <Link
                            className="text-link"
                            to={`/animals/${encodeURIComponent(animal.animal_id)}`}
                          >
                            View record{' '}
                            <span className="sr-only">{animal.animal_id}</span> →
                          </Link>
                        </td>
                      </tr>
                    )
                  })}
              </tbody>
            </table>
          </div>
        )}
        <ResultPagination total={matches.length} page={page} size={size} />
        <p className="results-caption">
          Missing values and invalid recorded values are shown explicitly.
          Exports contain matching metadata only, with spreadsheet formula
          protection.
        </p>
      </section>
    </div>
  )
}
