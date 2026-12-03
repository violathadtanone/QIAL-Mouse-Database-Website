import { useState } from 'react'
import { Link } from 'react-router-dom'
import type { ImageRecord } from '../types/research'
import { ResearchImage } from './ResearchImage'
import { ImageSourceDetails } from './DatasetFigure'
import { ImagingActions } from './ImagingActions'
import { thumbnailUrl } from '../utils/imagingUrls'

export function ImagingCard({ image, images, large = false }: { image: ImageRecord; images: ImageRecord[]; large?: boolean }) {
  const [direction,setDirection] = useState(1)
  const files = [image.thumbnail_l,image.thumbnail_f,image.thumbnail_r]
  return <article className={`imaging-card ${large ? 'imaging-card-large' : ''}`} data-image-id={image.image_id} data-source={image.img_source}>
    <div className="imaging-card-picture"><ResearchImage src={thumbnailUrl(files[direction])} alt={`Slice View ${direction+1}, ${image.label} ${image.image_type}, animal ${image.animal_id ?? 'not linked'}`} /><span className="modality-tag">{image.image_type} · {image.label === 'Labels' ? 'Segmentation' : image.label}</span></div>
    <div className="imaging-card-body"><h2><Link to={`/imaging/${encodeURIComponent(image.image_id)}`}>{image.img_source}</Link></h2><p className="scan-animal">Animal {image.animal_id ? <Link to={`/animals/${encodeURIComponent(image.animal_id)}`}>{image.animal_id}</Link> : 'not linked'} <span aria-hidden="true">·</span> {image.vivo_status}</p>
      <div className="view-controls" role="group" aria-label={`Slice previews for ${image.img_source}`}>{[0,1,2].map(index => <button type="button" key={index} aria-pressed={direction===index} onClick={() => setDirection(index)}>Slice View {index+1}</button>)}</div>
      {image.label === 'Labels' && <p className="small-copy">Segmentation labels identify regions; this is a derived label volume.</p>}
      <ImagingActions image={image} images={images} details={!large} />
      <ImageSourceDetails image={image} preview={files[direction]} />
    </div>
  </article>
}
