import { Link, useParams } from 'react-router-dom'
import { useResearchCatalog } from '../data/researchCatalog'
import { ImagingCard } from '../components/ImagingCard'
import { DataError } from '../components/DataStates'
import { downloadCsv } from '../utils/csvExport'
import { isDerivedSegmentationRecord } from '../data/prototypeImaging'

export function ScanDetails() {
  const { imageId = '' } = useParams()
  const query = useResearchCatalog()

  if (query.isPending) {
    return (
      <div className="record-page-shell">
        <section className="section container" role="status">
          <h1>MRI Imaging</h1>
          <p>Loading imaging metadata…</p>
        </section>
      </div>
    )
  }
  if (query.isError) {
    return (
      <div className="record-page-shell">
        <section className="section container">
          <h1>MRI Imaging</h1>
          <DataError onRetry={() => void query.refetch()} />
        </section>
      </div>
    )
  }

  const image = query.data.images.find((row) => row.image_id === imageId)
  if (!image) {
    return (
      <div className="record-page-shell">
        <section className="section container">
          <h1>Imaging record not found</h1>
          <Link to="/imaging">Return to MRI Imaging</Link>
        </section>
      </div>
    )
  }
  const isSegmentation = isDerivedSegmentationRecord(image)
  const pageTitle = isSegmentation
    ? 'Derived segmentation'
    : image.image_type === 'MRI'
      ? 'MRI Imaging record'
      : `${image.image_type} imaging record`

  return (
    <div className="record-page-shell">
      <section className="container record-page scan-record-page">
        <Link className="text-link" to="/imaging">
          ← MRI Imaging
        </Link>
        <div className="record-heading">
          <div>
            <span className="eyebrow">
              {isSegmentation
                ? 'DERIVED SEGMENTATION RECORD'
                : 'IMAGING RECORD'}
            </span>
            <h1>
              {pageTitle}: {image.img_source}
            </h1>
          </div>
          <div className="scan-detail-actions">
            {image.animal_id && (
              <Link
                className="text-link"
                to={`/animals/${encodeURIComponent(image.animal_id)}`}
              >
                Animal record →
              </Link>
            )}
            <button
              className="button button-outline record-action-button"
              onClick={() =>
                downloadCsv(
                  [Object.fromEntries(Object.entries(image))],
                  Object.keys(image),
                  `qial-${image.img_source}.csv`,
                )
              }
            >
              Export scan CSV
            </button>
          </div>
        </div>
        {isSegmentation && (
          <p className="small-copy">
            This is a derived segmentation label volume, not an independent MRI
            acquisition.
          </p>
        )}
        <ImagingCard image={image} images={query.data.images} large />
        <p className="small-copy scan-record-note">
          Neuroglancer opens in a separate tab and streams selected portions of
          the volume. Original files are downloaded directly from cloud storage
          when requested.
        </p>
      </section>
    </div>
  )
}
