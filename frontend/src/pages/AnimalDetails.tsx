import { Link, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { useResearchCatalog, studyNames, valueLabel } from '../data/researchCatalog'
import { animalCharacteristics } from '../data/animalMeasurements'
import { AnimalMeasurements, fieldLabel } from '../components/AnimalMeasurements'
import { ImagingCard } from '../components/ImagingCard'
import { DataError } from '../components/DataStates'
import { downloadCsv } from '../utils/csvExport'
import { animalMRIAvailability, animalMRIAvailabilityLabel, selectedMRIRecords } from '../data/prototypeImaging'
export function AnimalDetails(){
  const {animalId=''}=useParams(),catalog=useResearchCatalog()
  const query=useQuery({queryKey:['animal',animalId],queryFn:()=>animalCharacteristics(animalId),enabled:!!animalId})
  if(query.isPending||catalog.isPending)return <section className="section container" role="status"><h1>Animal record</h1><p>Loading animal characteristics and associated scans…</p></section>
  if(query.isError||catalog.isError)return <section className="section container"><h1>Animal record</h1><DataError onRetry={()=>{void query.refetch();void catalog.refetch()}}/></section>
  const animal=query.data
  if(!animal)return <section className="section container"><h1>Animal not found</h1><p>No existing animal record has this identifier.</p><Link to="/database">Return to Database</Link></section>
  const images=catalog.data.images.filter(image=>image.animal_id===animalId)
  const mriImages=images.filter(image=>image.image_type==='MRI')
  const selectedImages=selectedMRIRecords(mriImages)
  const selectedSources=new Set(selectedImages.map(image=>image.img_source))
  const otherMriImages=mriImages.filter(image=>!selectedSources.has(image.img_source))
  const otherImages=images.filter(image=>image.image_type!=='MRI')
  const mriAvailability=animalMRIAvailability(catalog.data.images,animalId)
  const extras=Object.entries(animal).filter(([key])=>!['animal_id','genotype','sex','diet','lifestyle','createdAt','updatedAt'].includes(key))
  return <section className="container record-page"><Link className="text-link" to="/database">← Database</Link><div className="record-heading"><div><span className="eyebrow">ANIMAL RECORD</span><h1>{animalId}</h1></div><button className="button button-outline" onClick={()=>downloadCsv([animal],Object.keys(animal),'qial-'+animalId+'.csv')}>Export animal CSV</button></div><dl className="characteristic-grid">{['genotype','sex','diet','lifestyle'].map(key=><div key={key}><dt>{fieldLabel(key)}</dt><dd>{valueLabel(animal[key])}</dd></div>)}</dl><p className="study-associations"><strong>Recorded study associations:</strong> {studyNames(catalog.data,animalId).join(' · ')||'Not recorded'}</p><p className="small-copy">Memberships can overlap and do not establish a diagnosis. Scans retain their own study assignments. HN denotes humanized NOS2.</p><section id="scans" className="animal-scans"><div className="section-heading"><div><span className="eyebrow">ASSOCIATED IMAGING</span><h2>{mriImages.length} MRI records</h2></div><Link to={`/imaging?q=${encodeURIComponent(animalId)}&collection=all`} className="text-link">Search all this animal’s imaging →</Link></div><p className="mri-availability" role="status">{animalMRIAvailabilityLabel(mriAvailability)}</p>{selectedImages.length>0&&<div className="imaging-grid">{selectedImages.map(image=><ImagingCard key={image.image_id} image={image} images={catalog.data.images}/>)}</div>}{otherMriImages.length>0&&<div className="animal-other-mri"><h3>{selectedImages.length?'Other associated MRI records':'Associated MRI records'}</h3><p className="small-copy">MRI not included in the current prototype collection</p><div className="imaging-grid">{otherMriImages.map(image=><ImagingCard key={image.image_id} image={image} images={catalog.data.images}/>)}</div></div>}{!mriImages.length&&<div className="empty-state"><p>MRI not available for this animal.</p></div>}{otherImages.length>0&&<p className="small-copy">Other non-MRI imaging records are preserved. <Link to={`/imaging?q=${encodeURIComponent(animalId)}&collection=all`}>View all associated imaging records</Link>.</p>}</section><details className="measurement-section"><summary>Additional recorded characteristics</summary><dl className="metadata-grid">{extras.map(([key,value])=><div key={key}><dt>{fieldLabel(key)}</dt><dd>{valueLabel(value)}</dd></div>)}</dl></details><AnimalMeasurements key={animalId} animalId={animalId}/></section>
}
