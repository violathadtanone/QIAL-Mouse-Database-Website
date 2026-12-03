import { useSearchParams } from 'react-router-dom'
import { missingValue, publicStudies, studyLabel, valueLabel, type ResearchCatalog } from '../data/researchCatalog'

export function CatalogFilters({ catalog, imaging = false }: { catalog: ResearchCatalog; imaging?: boolean }) {
  const [params, setParams] = useSearchParams()
  function change(key: string, value: string) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value); else next.delete(key)
    next.delete('page'); setParams(next, { replace: true })
  }
  const fields = [ ['genotype', 'Genotype'], ['sex', 'Sex'], ['diet', 'Diet'], ['lifestyle', 'Lifestyle'] ] as const
  function select(key: string, label: string, options: { value: string; label: string }[]) {
    return <label key={key} className="filter-field"><span>{label}</span><select value={params.get(key) ?? ''} onChange={event => change(key, event.target.value)}><option value="">All {label.toLowerCase()}</option>{options.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}</select></label>
  }
  function values(key: 'genotype' | 'sex' | 'diet' | 'lifestyle') {
    return [...new Set(catalog.animals.map(animal => animal[key] == null || animal[key] === '' ? missingValue : animal[key]!))].sort().map(value => ({ value, label: value === missingValue ? 'Not recorded' : valueLabel(value) }))
  }
  return <form className="catalog-filters" onSubmit={event => event.preventDefault()} aria-label={imaging ? 'Imaging search filters' : 'Animal search filters'}>
    <label className="filter-field search-field"><span>{imaging ? 'Search animal or imaging identifier' : 'Search animal ID'}</span><input type="search" value={params.get('q') ?? ''} placeholder={imaging ? 'Animal ID, scan name, or image ID' : 'Enter all or part of an animal ID'} onChange={event => change('q', event.target.value)} /></label>
    <div className="filter-grid">
      {fields.map(([key, label]) => select(key, label, values(key)))}
      {select('study', imaging ? 'Direct imaging study' : 'Recorded animal study', publicStudies(catalog).map(study => ({ value: study.study_id, label: studyLabel(study.study_name) })))}
      {imaging ? <>
        {select('modality', 'Modality', [...new Set(catalog.images.map(image => image.image_type))].sort().map(value => ({value, label:value})))}
        {select('kind', 'Recorded imaging type', [...new Set(catalog.images.map(image => image.label))].sort().map(value => ({value, label:value === 'Labels' ? 'Labels (segmentation)' : value})))}
      </> : select('imaging', 'Imaging records', [{ value: 'yes', label: 'With imaging' }, { value: 'no', label: 'Without imaging' }])}
    </div>
    <div className="filter-help"><p>HN denotes humanized NOS2. Genotype categories are kept separate. {imaging ? 'Study filters use the imaging record’s own assignment.' : 'Study filters use recorded animal memberships, which can overlap and do not indicate a diagnosis.'}</p><button type="button" className="text-button" onClick={() => setParams({})}>Reset filters</button></div>
  </form>
}
