import { useState } from 'react'
import { Link } from 'react-router-dom'
import type { ImageRecord } from '../types/research'
import { isDerivedSegmentationRecord } from '../data/prototypeImaging'
import { ResearchImage } from './ResearchImage'
import { ImageSourceDetails } from './DatasetFigure'
import { ImagingActions } from './ImagingActions'
import { thumbnailUrl } from '../utils/imagingUrls'

export function ImagingCard({ image, images, large = false, selected = false, recordLinkLabel, linkedTitle = true, linkedAnimal = true }: { image: ImageRecord; images: ImageRecord[]; large?: boolean; selected?: boolean; recordLinkLabel?: string; linkedTitle?: boolean; linkedAnimal?: boolean }) {
  const [direction,setDirection] = useState(1)
  const files = [image.thumbnail_l,image.thumbnail_f,image.thumbnail_r]
  const isSegmentation = isDerivedSegmentationRecord(image)
  return <article className={`imaging-card ${large ? 'imaging-card-large' : ''}`} data-image-id={image.image_id} data-source={image.img_source}>
    <div className="imaging-card-picture"><ResearchImage src={thumbnailUrl(files[direction])} alt={`Slice View ${direction+1}, ${isSegmentation ? 'derived segmentation' : `${image.label} ${image.image_type}`}, animal ${image.animal_id ?? 'not linked'}`} /><span className="modality-tag" data-kind={isSegmentation ? 'segmentation' : 'image'}>{isSegmentation ? 'Derived segmentation' : `${image.image_type} · ${image.label}`}</span></div>
    <div className="imaging-card-body"><h2>{linkedTitle ? <Link to={`/imaging/${encodeURIComponent(image.image_id)}`}>{image.img_source}</Link> : image.img_source}</h2><p className="scan-animal">Animal {image.animal_id ? linkedAnimal ? <Link to={`/animals/${encodeURIComponent(image.animal_id)}`}>{image.animal_id}</Link> : image.animal_id : 'not linked'} <span aria-hidden="true">·</span> {image.vivo_status}</p>
      {selected && <span className="selected-image-label">Selected MRI · prototype collection</span>}
      <div className="view-controls" role="group" aria-label={`Slice previews for ${image.img_source}`}>{[0,1,2].map(index => <button type="button" key={index} aria-pressed={direction===index} onClick={() => setDirection(index)}>Slice View {index+1}</button>)}</div>
      {isSegmentation && <p className="small-copy">Segmentation labels identify regions; this is a derived label volume, not an independent MRI acquisition.</p>}
      <ImagingActions image={image} images={images} details={!large} detailsLabel={recordLinkLabel} />
      <ImageSourceDetails image={image} preview={files[direction]} />
    </div>
  </article>
}
