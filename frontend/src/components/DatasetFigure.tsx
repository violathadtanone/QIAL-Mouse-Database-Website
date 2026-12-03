import { useShowcaseImages } from '../data/researchQueries'
import type { ShowcasePlacement } from '../data/imagingShowcase'
import type { ImageRecord } from '../types/research'
import { thumbnailUrl } from '../utils/imagingUrls'
import { ResearchImage } from './ResearchImage'
import { Skeleton } from './DataStates'

export function ImageSourceDetails({
  image,
  preview,
}: {
  image: ImageRecord
  preview: string | null
}) {
  return (
    <details className="source-details">
      <summary>Image source</summary>
      <dl>
        <div>
          <dt>Source</dt>
          <dd>{image.img_source}</dd>
        </div>
        <div>
          <dt>Image ID</dt>
          <dd>{image.image_id}</dd>
        </div>
        <div>
          <dt>Mouse</dt>
          <dd>{image.animal_id ?? 'Not linked'}</dd>
        </div>
        <div>
          <dt>Preview</dt>
          <dd>{preview ?? 'Not available'}</dd>
        </div>
      </dl>
    </details>
  )
}

export function SourceFigure({
  image,
  compact = false,
}: {
  image: ImageRecord
  compact?: boolean
}) {
  return (
    <figure
      className={`dataset-figure ${compact ? 'dataset-figure-compact' : ''}`}
      data-source={image.img_source}
      data-image-id={image.image_id}
    >
      <div className="dataset-image">
        <ResearchImage
          src={thumbnailUrl(image.thumbnail_f)}
          alt={`${image.label} ${image.image_type} preview from QIAL, mouse ${image.animal_id ?? 'not linked'}`}
        />
      </div>
      <figcaption>
        <span>
          {image.label} <span aria-hidden="true">·</span> {image.image_type}
        </span>
        <ImageSourceDetails image={image} preview={image.thumbnail_f} />
      </figcaption>
    </figure>
  )
}
export function DatasetFigure({
  placement,
  compact = false,
}: {
  placement: ShowcasePlacement
  compact?: boolean
}) {
  const query = useShowcaseImages()
  const image = query.data?.[placement]
  if (query.isPending)
    return (
      <div
        className="dataset-placeholder"
        aria-label="Loading QIAL imaging preview"
      >
        <Skeleton />
      </div>
    )
  if (!image)
    return (
      <div className="dataset-placeholder">Research preview unavailable</div>
    )
  return <SourceFigure image={image} compact={compact} />
}
