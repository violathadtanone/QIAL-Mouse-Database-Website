import { useId, useState } from 'react'
import { Link } from 'react-router-dom'
import { useFeaturedScan, useShowcaseImages } from '../data/researchQueries'
import { thumbnailUrl } from '../utils/imagingUrls'
import { ResearchImage } from './ResearchImage'
import { Icon } from './Icon'
import { Skeleton } from './DataStates'
import { ImageSourceDetails } from './DatasetFigure'

export function ScanPreview({
  large = false,
  variant = 'featured',
}: {
  large?: boolean
  variant?: 'hero' | 'featured'
}) {
  const featured = useFeaturedScan(variant === 'featured')
  const showcase = useShowcaseImages(variant === 'hero')
  const query = variant === 'hero' ? showcase : featured
  const [direction, setDirection] = useState<0 | 1 | 2>(1)
  const [showOverlay, setShowOverlay] = useState(variant === 'hero')
  const explanationId = useId()
  const imageId = useId()
  const scan = variant === 'hero' ? showcase.data?.hero : featured.data?.image
  const thumbnails = scan
    ? [scan.thumbnail_l, scan.thumbnail_f, scan.thumbnail_r]
    : []
  const overlayPreview =
    variant === 'hero' && scan?.img_source === 'N58361_fa'
      ? `${import.meta.env.BASE_URL}imaging/n58361-fa-segmentation.png`
      : null
  const previewSource =
    showOverlay && overlayPreview
      ? overlayPreview
      : thumbnailUrl(thumbnails[direction] ?? null)
  return (
    <div
      className={`scan-preview ${variant === 'hero' ? 'scan-preview-hero' : ''} ${large ? 'scan-preview-large' : ''}`}
      aria-label="QIAL MRI slice previews"
      data-source={scan?.img_source}
      data-image-id={scan?.image_id}
    >
      <div className="scan-toolbar">
        <span>
          <i className="live-dot" />
          {showOverlay && overlayPreview
            ? 'VERIFIED FA + SEGMENTATION'
            : 'MRI SLICE PREVIEWS'}
        </span>
        <Icon name="layers" width="17" />
      </div>
      <div className="scan-canvas" id={imageId}>
        <span className="scan-corner corner-tl" />
        <span className="scan-corner corner-tr" />
        <span className="scan-corner corner-bl" />
        <span className="scan-corner corner-br" />
        {query.isPending ? (
          <div className="scan-loading" role="status">
            <Skeleton />
            <span>Loading research preview…</span>
          </div>
        ) : (
          <ResearchImage
            src={previewSource}
            alt={
              showOverlay && overlayPreview
                ? 'Neuroglancer visualization of QIAL FA volume N58361_fa with its compatible segmentation layer, animal 200302_7'
                : scan
                ? `Slice View ${direction + 1} of ${scan.label} ${scan.image_type}, mouse ${scan.animal_id ?? 'unlinked'}, source ${scan.img_source}`
                : 'Research MRI preview unavailable'
            }
            priority={!large}
          />
        )}
        {scan && (
          <div className="scan-caption">
            <span>
              {scan.label} <span className="caption-separator">/</span>{' '}
              {scan.vivo_status}
            </span>
            <span>{scan.image_type}</span>
          </div>
        )}
      </div>
      <div className="scan-bottom">
        <div>
          {scan ? (
            <>
              <strong>{scan.img_source}</strong>
              <span>Mouse {scan.animal_id ?? 'not linked'}</span>
            </>
          ) : (
            <span>
              {query.isError
                ? 'Preview temporarily unavailable'
                : query.isPending
                  ? 'Connecting to collection'
                  : 'No featured scan available'}
            </span>
          )}
        </div>
        <div
          className="view-controls"
          role="group"
          aria-label={variant === 'hero' ? 'QIAL preview views' : 'Slice previews'}
          aria-describedby={explanationId}
        >
          {variant === 'hero' && overlayPreview && (
            <button
              type="button"
              aria-pressed={showOverlay}
              aria-controls={imageId}
              onClick={() => setShowOverlay(true)}
            >
              Segmentation overlay
            </button>
          )}
          {[0, 1, 2].map((i) => (
            <button
              key={i}
              type="button"
              aria-label={`Slice View ${i + 1}`}
              aria-controls={imageId}
              title={`Show stored slice view ${i + 1} from this imaging volume`}
              aria-pressed={!showOverlay && direction === i}
              disabled={!scan}
              onClick={() => {
                setDirection(i as 0 | 1 | 2)
                setShowOverlay(false)
              }}
            >
              Slice View {i + 1}
            </button>
          ))}
        </div>
      </div>
      <p className="preview-explanation" id={explanationId}>
        {showOverlay && overlayPreview
          ? 'Colors show the compatible segmentation label layer over the recorded FA volume; they are not diagnostic.'
          : 'Different directional slices of the same imaging volume.'}
      </p>
      {scan && (
        <ImageSourceDetails
          image={scan}
          preview={
            showOverlay && overlayPreview
              ? 'Verified Neuroglancer screenshot: FA with compatible segmentation'
              : thumbnails[direction] ?? null
          }
        />
      )}
      {variant === 'hero' && (
        <Link className="preview-record-link" to="/imaging?q=N58361_fa">
          View source imaging record
        </Link>
      )}
      <span className="sr-only" role="status">
        Slice View {direction + 1} selected
      </span>
      {query.isError && (
        <button className="preview-retry" onClick={() => void query.refetch()}>
          Retry preview
        </button>
      )}
    </div>
  )
}
