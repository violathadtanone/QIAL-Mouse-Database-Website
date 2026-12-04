import { useQuery } from '@tanstack/react-query'
import { researchClient } from './supabaseClient'
import { collectPages } from './researchOverview'
import type { AnimalSummary, ImageRecord, Membership, Study } from '../types/research'

export interface ResearchCatalog {
  animals: AnimalSummary[]
  images: ImageRecord[]
  memberships: Membership[]
  studies: Study[]
}
export async function getResearchCatalog(): Promise<ResearchCatalog> {
  const db = await researchClient()
  async function rows<T>(table: string, fields: string, order: string[]): Promise<T[]> {
    return collectPages<T>(async (from, to) => {
      let request = db.from(table).select(fields)
      for (const key of order) request = request.order(key)
      const result = await request.range(from, to)
      if (result.error) throw new Error('The complete research metadata could not be retrieved. Please retry.')
      return (result.data ?? []) as T[]
    })
  }
  const [animals, images, memberships, studies] = await Promise.all([
    rows<AnimalSummary>('Animal', 'animal_id,genotype,sex,diet,lifestyle', ['animal_id']),
    rows<ImageRecord>('Image', 'image_id,animal_id,img_source,thumbnail_l,thumbnail_f,thumbnail_r,image_type,label,vivo_status,label_image,file_type,precomputed,study_id', ['image_id']),
    rows<Membership>('AnimalStudiesJoin', 'animal_id,study_id', ['animal_id', 'study_id']),
    rows<Study>('Studies', 'study_id,study_name', ['study_id']),
  ])
  const catalog = { animals, images, memberships, studies }
  if (JSON.stringify(catalog).length > 12_000_000) throw new Error('The metadata exceeds this browser’s retrieval budget. Please contact the database maintainers.')
  return catalog
}
export function useResearchCatalog(enabled = true) {
  return useQuery({ queryKey: ['research-catalog'], queryFn: getResearchCatalog, enabled })
}
export function publicStudies(catalog: ResearchCatalog) {
  return catalog.studies.filter(study => ['Alzheimers', 'Cardiovascular'].includes(study.study_name))
}
export function studyLabel(name: string) { return name === 'Alzheimers' ? 'Alzheimer’s' : name }
export function studyNames(catalog: ResearchCatalog, animalId: string) {
  const ids = new Set(catalog.memberships.filter(row => row.animal_id === animalId).map(row => row.study_id))
  return publicStudies(catalog).filter(study => ids.has(study.study_id)).map(study => studyLabel(study.study_name))
}
export const missingValue = '__missing__'
export function valueLabel(value: unknown): string {
  if (value === null || value === undefined || value === '') return 'Not recorded'
  if (String(value).startsWith('#')) return `Invalid recorded value (${String(value)})`
  return String(value)
}
export interface SearchCriteria { q: string; genotype: string; sex: string; diet: string; lifestyle: string; study: string; imaging: string; modality: string; kind: string }
export function searchCriteria(params: URLSearchParams): SearchCriteria {
  return Object.fromEntries(['q', 'genotype', 'sex', 'diet', 'lifestyle', 'study', 'imaging', 'modality', 'kind'].map(key => [key, params.get(key) ?? ''])) as unknown as SearchCriteria
}
function matchesValue(value: unknown, selected: string) {
  return !selected || (selected === missingValue ? value == null || value === '' : String(value ?? '').toLocaleLowerCase() === selected.toLocaleLowerCase())
}
export function animalMatches(animal: AnimalSummary, filters: SearchCriteria) {
  return (['genotype', 'sex', 'diet', 'lifestyle'] as const).every(key => matchesValue(animal[key], filters[key]))
}
export function filterAnimals(catalog: ResearchCatalog, filters: SearchCriteria) {
  const memberIds = new Set(catalog.memberships.filter(row => row.study_id === filters.study).map(row => row.animal_id))
  const imaged = new Set(catalog.images.map(row => row.animal_id))
  return catalog.animals.filter(animal => animal.animal_id.toLowerCase().includes(filters.q.trim().toLowerCase()) && animalMatches(animal, filters) && (!filters.study || memberIds.has(animal.animal_id)) && (!filters.imaging || imaged.has(animal.animal_id) === (filters.imaging === 'yes')))
}
export function filterImages(catalog: ResearchCatalog, filters: SearchCriteria) {
  const animals = new Map(catalog.animals.map(row => [row.animal_id, row]))
  return catalog.images.filter(image => {
    const animal = image.animal_id ? animals.get(image.animal_id) : undefined
    const query = filters.q.trim().toLowerCase()
    return [image.image_id, image.img_source, image.animal_id ?? ''].some(value => value.toLowerCase().includes(query)) && (!filters.study || image.study_id === filters.study) && matchesValue(image.image_type, filters.modality) && matchesValue(image.label, filters.kind) && (animal ? animalMatches(animal, filters) : ![filters.genotype, filters.sex, filters.diet, filters.lifestyle].some(Boolean))
  })
}
export function sortAnimals(rows: AnimalSummary[], sort: string) {
  const descending = sort.endsWith('-desc')
  const field = sort.replace(/-(asc|desc)$/, '') as keyof AnimalSummary
  const key = ['animal_id', 'genotype', 'sex', 'diet', 'lifestyle'].includes(field) ? field : 'animal_id'
  return [...rows].sort((a,b) => (String(a[key] ?? '').localeCompare(String(b[key] ?? ''), undefined, { numeric: true }) || a.animal_id.localeCompare(b.animal_id)) * (descending ? -1 : 1))
}
export function pageNumber(params: URLSearchParams, total: number, size: number) {
  const requested = Number(params.get('page') || 1)
  return Math.min(Math.max(1, Number.isFinite(requested) ? Math.floor(requested) : 1), Math.max(1, Math.ceil(total / size)))
}
