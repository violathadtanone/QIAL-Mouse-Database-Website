import { useState } from 'react'
import { Link } from 'react-router-dom'
import type { ImageRecord } from '../types/research'
import { isDerivedSegmentationRecord } from '../data/prototypeImaging'
import { ResearchImage } from './ResearchImage'
import { ImagingActions } from './ImagingActions'
import { thumbnailUrl } from '../utils/imagingUrls'
import {
  MissingCloudObject,
  originalFilename,
  useOriginalFileMetadata,
  useViewerMetadata,
} from '../data/imagingAvailability'

function fileSizeLabel(size: string | undefined) {
  const bytes = size ? Number(size) : Number.NaN
  if (!Number.isFinite(bytes) || bytes < 0) {
    return 'Not verified'
  }
  return `${(bytes / 1024 / 1024).toFixed(2)} MiB`
}

function ScanInformation({
  image,
  preview,
}: {
  image: ImageRecord
  preview: string | null
}) {
  const volume = useViewerMetadata(image)
  let filename = ''
  try {
    filename = originalFilename(image)
  } catch {
    filename = ''
  }
  const original = useOriginalFileMetadata(filename)
  const volumeInfo = volume.data?.info
  const scale = volumeInfo?.scales[0]

  return (
    <details className="scan-info-accordion">
      <summary>Scan Information</summary>
      <dl className="metadata-grid">
        <div>
          <dt>Original filename</dt>
          <dd>{filename || 'Not available'}</dd>
        </div>
        <div>
          <dt>File size</dt>
          <dd>
            {!filename
              ? 'Not available'
              : original.isSuccess
                ? fileSizeLabel(original.data.size)
                : original.isPending
                  ? 'Checking…'
                  : original.error instanceof MissingCloudObject
                    ? 'Unavailable'
                    : 'Not verified'}
          </dd>
        </div>
        <div>
          <dt>Image identifier</dt>
          <dd>{image.image_id}</dd>
        </div>
        <div>
          <dt>Recorded modality</dt>
          <dd>{image.image_type || 'Not recorded'}</dd>
        </div>
        <div>
          <dt>Recorded imaging type</dt>
          <dd>
            {isDerivedSegmentationRecord(image)
              ? 'Derived segmentation'
              : image.label || 'Not recorded'}
          </dd>
        </div>
        <div>
          <dt>Acquisition</dt>
          <dd>{image.vivo_status || 'Not recorded'}</dd>
        </div>
        <div>
          <dt>Direct imaging study assignment</dt>
          <dd>{image.study_id || 'Not recorded'}</dd>
        </div>
        <div>
          <dt>Source identifier</dt>
          <dd>{image.img_source}</dd>
        </div>
        <div>
          <dt>Animal ID</dt>
          <dd>{image.animal_id ?? 'Not linked'}</dd>
        </div>
        <div>
          <dt>Preview thumbnail</dt>
          <dd>{preview ?? 'Not available'}</dd>
        </div>
        {scale && volumeInfo && (
          <>
            <div>
              <dt>Volume dimensions</dt>
              <dd>{scale.size.join(' × ')} voxels</dd>
            </div>
            <div>
              <dt>Voxel resolution</dt>
              <dd>
                {scale.resolution.map((value) => value / 1000).join(' × ')} µm
              </dd>
            </div>
            <div>
              <dt>Resolution levels</dt>
              <dd>{volumeInfo.scales.length}</dd>
            </div>
            <div>
              <dt>Layer type</dt>
              <dd>{volumeInfo.type}</dd>
            </div>
            <div>
              <dt>Normalization</dt>
              <dd>
                {volume.data?.normalization
                  ? `${volume.data.normalization.lower} – ${volume.data.normalization.upper}`
                  : volumeInfo.type === 'segmentation'
                    ? 'Not applicable'
                    : 'Unavailable'}
              </dd>
            </div>
          </>
        )}
      </dl>
    </details>
  )
}

export function ImagingCard({
  image,
  images,
  large = false,
  linkedAnimal = true,
}: {
  image: ImageRecord
  images: ImageRecord[]
  large?: boolean
  linkedAnimal?: boolean
}) {
  const [direction, setDirection] = useState(1)
  const files = [image.thumbnail_l, image.thumbnail_f, image.thumbnail_r]
  const isSegmentation = isDerivedSegmentationRecord(image)
  return (
    <article
      className={`imaging-card ${large ? 'imaging-card-large' : ''}`}
      data-image-id={image.image_id}
      data-source={image.img_source}
    >
      <div className="imaging-card-picture">
        <ResearchImage
          src={thumbnailUrl(files[direction])}
          alt={`Slice View ${direction + 1}, ${
            isSegmentation
              ? 'derived segmentation'
              : `${image.label} ${image.image_type}`
          }, animal ${image.animal_id ?? 'not linked'}`}
        />
        <span
          className="modality-tag"
          data-kind={isSegmentation ? 'segmentation' : 'image'}
        >
          {isSegmentation
            ? 'Derived segmentation'
            : `${image.image_type} · ${image.label}`}
        </span>
      </div>
      <div className="imaging-card-body">
        <h2>{image.img_source}</h2>
        <p className="scan-animal">
          Animal{' '}
          {image.animal_id ? (
            linkedAnimal ? (
              <Link to={`/animals/${encodeURIComponent(image.animal_id)}`}>
                {image.animal_id}
              </Link>
            ) : (
              image.animal_id
            )
          ) : (
            'not linked'
          )}{' '}
          <span aria-hidden="true">·</span> {image.vivo_status}
        </p>
        <div
          className="view-controls"
          role="group"
          aria-label={`Slice previews for ${image.img_source}`}
        >
          {[0, 1, 2].map((index) => (
            <button
              type="button"
              key={index}
              aria-pressed={direction === index}
              onClick={() => setDirection(index)}
            >
              Slice View {index + 1}
            </button>
          ))}
        </div>
        {isSegmentation && (
          <p className="small-copy">
            Segmentation labels identify regions; this is a derived label
            volume, not an independent MRI acquisition.
          </p>
        )}
        <ImagingActions image={image} images={images} />
        <ScanInformation image={image} preview={files[direction]} />
      </div>
    </article>
  )
}
