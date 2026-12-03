import { useSearchParams } from 'react-router-dom'
import { useResearchCatalog,filterImages,searchCriteria,pageNumber } from '../data/researchCatalog'
import { CatalogFilters } from '../components/CatalogFilters'
import { ImagingCard } from '../components/ImagingCard'
import { ResultPagination } from '../components/ResultPagination'
import { DataError } from '../components/DataStates'
import { downloadCsv } from '../utils/csvExport'
import { selectedMRIRecords } from '../data/prototypeImaging'
export function Imaging(){
  const query=useResearchCatalog(),[params,setParams]=useSearchParams()
  if(query.isPending)return <section className="section container" role="status"><h1>Imaging</h1><p>Loading complete imaging metadata…</p></section>
  if(query.isError)return <section className="section container"><h1>Imaging</h1><DataError message={query.error.message} onRetry={()=>void query.refetch()}/></section>
  const sort=params.get('sort')??'source-asc'
  const selectedImages=selectedMRIRecords(query.data.images)
  const showAll=params.get('collection')==='all'
  const collectionImages=showAll?query.data.images:selectedImages
  const matches=[...filterImages({...query.data,images:collectionImages},searchCriteria(params))].sort((a,b)=>(a.img_source.localeCompare(b.img_source,undefined,{numeric:true})||a.image_id.localeCompare(b.image_id))*(sort==='source-desc'?-1:1))
  const size=12,page=pageNumber(params,matches.length,size)
  function toggleCollection(){
    const next=new URLSearchParams(params)
    if(showAll)next.delete('collection');else next.set('collection','all')
    next.delete('page')
    setParams(next)
  }
  return <div className="imaging-page"><section className="container catalog-intro"><span className="eyebrow">QIAL-DB · IMAGING RECORDS</span><h1>Imaging</h1><p>{showAll?'Browse all recorded MRI and CT data, open supported volumes in Neuroglancer, and download original files.':'Selected Imaging Collection'}</p>{!showAll&&<p className="small-copy">This prototype presents {selectedImages.length.toLocaleString('en-US')} selected imaging records with usable previews and interactive visualization support. Additional imaging records remain preserved for future integration.</p>}</section><section className="container catalog-content"><CatalogFilters catalog={query.data} imaging/><div className="results-toolbar"><h2 id="result-heading" tabIndex={-1} aria-live="polite">{matches.length.toLocaleString('en-US')} matching imaging records</h2><div className="toolbar-actions"><button className="button button-outline" onClick={toggleCollection}>{showAll?'Show selected collection':`Browse all ${query.data.images.length.toLocaleString('en-US')} imaging records`}</button><label>Sort by <select aria-label="Sort imaging" value={sort} onChange={event=>{const next=new URLSearchParams(params);next.set('sort',event.target.value);next.delete('page');setParams(next)}}><option value="source-asc">Scan name (ascending)</option><option value="source-desc">Scan name (descending)</option></select></label><button className="button button-outline" disabled={!matches.length||matches.length>5000} onClick={()=>downloadCsv(matches.map(image=>({...image})),['image_id','animal_id','img_source','image_type','label','vivo_status','study_id','label_image','file_type'],'qial-imaging-records.csv')}>Export matching CSV</button></div></div><p className="small-copy results-note">Study filters use direct imaging assignments, independently of animal study membership. Labels are derived segmentation volumes; FA, T1, and T1 Map remain distinct recorded types.</p><p className="imaging-preview-note">Slice View 1, 2, and 3 show different directional slices of the same volume; anatomical plane names are not verified for these stored previews.</p>{matches.length?<div className="imaging-grid">{matches.slice((page-1)*size,page*size).map(image=><ImagingCard key={image.image_id} image={image} images={query.data.images}/>)}</div>:<div className="empty-state"><h3>No matching imaging records</h3><p>Remove a filter or try a different identifier.</p></div>}<ResultPagination total={matches.length} page={page} size={size} label="Imaging result pages"/></section></div>
}
