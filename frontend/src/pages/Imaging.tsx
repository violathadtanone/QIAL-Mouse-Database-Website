import { useSearchParams } from 'react-router-dom'
import {
  filterImages,
  pageNumber,
  searchCriteria,
  useResearchCatalog,
} from '../data/researchCatalog'
import { CatalogFilters } from '../components/CatalogFilters'
import { ImagingCard } from '../components/ImagingCard'
import { ResultPagination } from '../components/ResultPagination'
import { DataError } from '../components/DataStates'
import { downloadCsv } from '../utils/csvExport'
import { selectedMRIRecords } from '../data/prototypeImaging'
import { PageHeaderIllustration } from '../components/PageHeaderIllustration'

export function Imaging() {
  const query = useResearchCatalog()
  const [params, setParams] = useSearchParams()

  if (query.isPending) {
    return (
      <section className="section container" role="status">
        <h1>MRI Imaging</h1>
        <p>Loading complete imaging metadata…</p>
      </section>
    )
  }
  if (query.isError) {
    return (
      <section className="section container">
        <h1>MRI Imaging</h1>
        <DataError
          message={query.error.message}
          onRetry={() => void query.refetch()}
        />
      </section>
    )
  }

  const sort = params.get('sort') ?? 'source-asc'
  const selectedImages = selectedMRIRecords(query.data.images)
  const matches = [
    ...filterImages(
      { ...query.data, images: selectedImages },
      searchCriteria(params),
    ),
  ].sort(
    (a, b) =>
      (a.img_source.localeCompare(b.img_source, undefined, {
        numeric: true,
      }) || a.image_id.localeCompare(b.image_id)) *
      (sort === 'source-desc' ? -1 : 1),
  )
  const size = 12
  const page = pageNumber(params, matches.length, size)

  return (
    <div className="imaging-page">
      <section className="container catalog-intro research-page-header">
        <span className="eyebrow">QIAL-DB · MRI IMAGING</span>
        <h1>MRI Imaging</h1>
        <p>Selected MRI prototype collection</p>
        <p className="small-copy">
          This prototype presents{' '}
          {selectedImages.length.toLocaleString('en-US')} selected MRI
          acquisitions. Compatible segmentations are identified separately;
          other imaging records are not included in this gallery.
        </p>
        <PageHeaderIllustration variant="imaging" />
      </section>
      <section className="container catalog-content">
        <CatalogFilters
          catalog={{ ...query.data, images: selectedImages }}
          imaging
        />
        <div className="results-toolbar">
          <h2 id="result-heading" tabIndex={-1} aria-live="polite">
            {matches.length.toLocaleString('en-US')} matching imaging records
          </h2>
          <div className="toolbar-actions">
            <label>
              Sort by
              <select
                aria-label="Sort imaging"
                value={sort}
                onChange={(event) => {
                  const next = new URLSearchParams(params)
                  next.set('sort', event.target.value)
                  next.delete('page')
                  setParams(next)
                }}
              >
                <option value="source-asc">Scan name (ascending)</option>
                <option value="source-desc">Scan name (descending)</option>
              </select>
            </label>
            <button
              className="button button-outline"
              disabled={!matches.length || matches.length > 5000}
              onClick={() =>
                downloadCsv(
                  matches.map((image) => ({ ...image })),
                  [
                    'image_id',
                    'animal_id',
                    'img_source',
                    'image_type',
                    'label',
                    'vivo_status',
                    'study_id',
                    'label_image',
                    'file_type',
                  ],
                  'qial-imaging-records.csv',
                )
              }
            >
              Export matching CSV
            </button>
          </div>
        </div>
        <div className="imaging-gallery-notes" role="note" aria-label="Imaging notes">
          <p>
            <strong>Study and imaging types:</strong> Study filters reflect
            recorded scan assignments rather than animal study memberships.
            Segmentation labels are derived from imaging data.
          </p>
          <p>
            <strong>Slice views:</strong> Views 1–3 show different directional
            slices of the same imaging volume.
            <span className="imaging-note-help">
              <button
                type="button"
                aria-label="About anatomical plane labels"
                aria-describedby="slice-plane-help"
              >
                ?
              </button>
              <span id="slice-plane-help" role="tooltip">
                Anatomical plane names for these stored previews have not been
                verified.
              </span>
            </span>
          </p>
        </div>
        {matches.length ? (
          <div className="imaging-grid">
            {matches
              .slice((page - 1) * size, page * size)
              .map((image) => (
                <ImagingCard
                  key={image.image_id}
                  image={image}
                  images={query.data.images}
                />
              ))}
          </div>
        ) : (
          <div className="empty-state">
            <h3>No matching imaging records</h3>
            <p>Remove a filter or try a different identifier.</p>
          </div>
        )}
        <ResultPagination
          total={matches.length}
          page={page}
          size={size}
          label="Imaging result pages"
        />
      </section>
    </div>
  )
}
