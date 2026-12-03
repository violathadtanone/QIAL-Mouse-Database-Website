import { Link, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { useResearchCatalog, studyLabel } from '../data/researchCatalog'
import {
  cloudJson,
  originalFilename,
  useViewerMetadata,
} from '../data/imagingAvailability'
import { ImagingCard } from '../components/ImagingCard'
import { DataError } from '../components/DataStates'
import { downloadCsv } from '../utils/csvExport'
import type { ImageRecord } from '../types/research'
import { isDerivedSegmentationRecord } from '../data/prototypeImaging'

function FileInformation({ image }: { image: ImageRecord }) {
  const query = useQuery({
    queryKey: ['original-file', image.img_source, image.file_type],
    queryFn: () =>
      cloudJson<{ name: string; size: string; contentType?: string }>(
        `nifti/${originalFilename(image)}`,
        false,
      ),
    retry: false,
  })
  const volume = useViewerMetadata(image)

  return (
    <aside className="file-information">
      <h2>Recorded scan information</h2>
      <dl className="metadata-grid">
        <div>
          <dt>Original filename</dt>
          <dd>{originalFilename(image)}</dd>
        </div>
        <div>
          <dt>File size</dt>
          <dd>
            {query.isSuccess
              ? `${(Number(query.data.size) / 1024 / 1024).toFixed(2)} MiB`
              : query.isPending
                ? 'Checking…'
                : 'File information unavailable'}
          </dd>
        </div>
        <div>
          <dt>Image identifier</dt>
          <dd>{image.image_id}</dd>
        </div>
        <div>
          <dt>Recorded modality</dt>
          <dd>{image.image_type}</dd>
        </div>
        <div>
          <dt>Recorded imaging type</dt>
          <dd>{isDerivedSegmentationRecord(image) ? 'Derived segmentation' : image.label}</dd>
        </div>
        <div>
          <dt>Acquisition</dt>
          <dd>{image.vivo_status}</dd>
        </div>
      </dl>
      {query.isError && (
        <>
          <p role="status">Original-file availability could not be verified.</p>
          <button className="text-button" onClick={() => void query.refetch()}>
            Retry file information
          </button>
        </>
      )}
      {volume.data && (
        <details className="measurement-section">
          <summary>Interactive volume metadata</summary>
          <dl className="metadata-grid">
            <div>
              <dt>Volume dimensions</dt>
              <dd>{volume.data.info.scales[0].size.join(' × ')} voxels</dd>
            </div>
            <div>
              <dt>Resolution</dt>
              <dd>
                {volume.data.info.scales[0].resolution
                  .map((value) => value / 1000)
                  .join(' × ')}{' '}
                µm
              </dd>
            </div>
            <div>
              <dt>Resolution levels</dt>
              <dd>{volume.data.info.scales.length}</dd>
            </div>
            <div>
              <dt>Layer type</dt>
              <dd>{volume.data.info.type}</dd>
            </div>
            <div>
              <dt>Normalization</dt>
              <dd>
                {volume.data.normalization
                  ? `${volume.data.normalization.lower} – ${volume.data.normalization.upper}`
                  : 'Default contrast / not applicable'}
              </dd>
            </div>
          </dl>
        </details>
      )}
    </aside>
  )
}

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
  const study = query.data.studies.find(
    (row) => row.study_id === image.study_id,
  )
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
            {isSegmentation ? 'DERIVED SEGMENTATION RECORD' : 'IMAGING RECORD'}
          </span>
          <h1>{pageTitle}: {image.img_source}</h1>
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
      <p className="study-associations">
        <strong>Direct imaging study assignment:</strong>{' '}
        {study ? studyLabel(study.study_name) : 'Not recorded'}
      </p>
      {isSegmentation && (
        <p className="small-copy">
          This is a derived segmentation label volume, not an independent MRI
          acquisition.
        </p>
      )}
      <div className="scan-detail-layout">
        <ImagingCard image={image} images={query.data.images} large />
        <FileInformation image={image} />
      </div>
      <p className="small-copy scan-record-note">
        Neuroglancer opens in a separate tab and streams selected portions of
        the volume. Original files are downloaded directly from cloud storage
        when requested.
      </p>
      </section>
    </div>
  )
}
