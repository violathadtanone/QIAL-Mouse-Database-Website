import { Link, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { useResearchCatalog, studyLabel } from '../data/researchCatalog'
import { cloudJson, originalFilename, useViewerMetadata } from '../data/imagingAvailability'
import { ImagingCard } from '../components/ImagingCard'
import { DataError } from '../components/DataStates'
import type { ImageRecord } from '../types/research'
function FileInformation({image}:{image:ImageRecord}){
  const query=useQuery({queryKey:['original-file',image.img_source,image.file_type],queryFn:()=>cloudJson<{name:string;size:string;contentType?:string}>(`nifti/${originalFilename(image)}`,false),retry:false})
  const volume=useViewerMetadata(image)
  return <aside className="file-information"><h2>Recorded scan information</h2><dl className="metadata-grid"><div><dt>Original filename</dt><dd>{originalFilename(image)}</dd></div><div><dt>File size</dt><dd>{query.isSuccess?`${(Number(query.data.size)/1024/1024).toFixed(2)} MiB`:query.isPending?'Checking…':'File information unavailable'}</dd></div><div><dt>Image identifier</dt><dd>{image.image_id}</dd></div><div><dt>Recorded modality</dt><dd>{image.image_type}</dd></div><div><dt>Recorded imaging type</dt><dd>{image.label}</dd></div><div><dt>Acquisition</dt><dd>{image.vivo_status}</dd></div></dl>{query.isError&&<><p role="status">Original-file availability could not be verified.</p><button className="text-button" onClick={()=>void query.refetch()}>Retry file information</button></>}{volume.data&&<details className="measurement-section"><summary>Interactive volume metadata</summary><dl className="metadata-grid"><div><dt>Volume dimensions</dt><dd>{volume.data.info.scales[0].size.join(' × ')} voxels</dd></div><div><dt>Resolution</dt><dd>{volume.data.info.scales[0].resolution.map(value=>value/1000).join(' × ')} µm</dd></div><div><dt>Resolution levels</dt><dd>{volume.data.info.scales.length}</dd></div><div><dt>Layer type</dt><dd>{volume.data.info.type}</dd></div><div><dt>Normalization</dt><dd>{volume.data.normalization?`${volume.data.normalization.lower} – ${volume.data.normalization.upper}`:'Default contrast / not applicable'}</dd></div></dl></details>}</aside>
}
export function ScanDetails(){
  const {imageId=''}=useParams(),query=useResearchCatalog()
  if(query.isPending)return <section className="section container" role="status"><h1>Imaging record</h1><p>Loading imaging metadata…</p></section>
  if(query.isError)return <section className="section container"><h1>Imaging record</h1><DataError onRetry={()=>void query.refetch()}/></section>
  const image=query.data.images.find(row=>row.image_id===imageId)
  if(!image)return <section className="section container"><h1>Imaging record not found</h1><Link to="/imaging">Return to Imaging</Link></section>
  const study=query.data.studies.find(row=>row.study_id===image.study_id)
  return <section className="container record-page"><Link className="text-link" to="/imaging">← Imaging</Link><div className="record-heading"><div><span className="eyebrow">IMAGING RECORD</span><h1>{image.img_source}</h1></div></div><p className="study-associations"><strong>Direct imaging study assignment:</strong> {study?studyLabel(study.study_name):'Not recorded'}</p><div className="scan-detail-layout"><ImagingCard image={image} images={query.data.images} large/><FileInformation image={image}/></div><p className="small-copy">Neuroglancer opens in a separate tab and streams selected portions of the volume. Original files are downloaded directly from cloud storage when requested.</p></section>
}
