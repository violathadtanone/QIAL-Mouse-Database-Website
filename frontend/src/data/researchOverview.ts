import { researchClient } from './supabaseClient'
import type {
  FeaturedScan,
  ImageRecord,
  AnimalSummary,
  Membership,
  Overview,
  Study,
  StudySummary,
} from '../types/research'
import { selectedMRIRecords } from './prototypeImaging'

const PAGE_SIZE = 500
const MAX_PAGES = 100
type OverviewImage = Pick<
  ImageRecord,
  'image_id' | 'animal_id' | 'img_source' | 'image_type' | 'label' | 'precomputed'
>

export async function collectPages<T>(
  fetchPage: (from: number, to: number) => Promise<T[]>,
  pageSize = PAGE_SIZE,
): Promise<T[]> {
  const rows: T[] = []
  for (let page = 0; page < MAX_PAGES; page++) {
    const batch = await fetchPage(page * pageSize, (page + 1) * pageSize - 1)
    rows.push(...batch)
    if (batch.length < pageSize) return rows
  }
  throw new Error(
    'The research collection exceeded this preview’s retrieval limit. Please try again later.',
  )
}

export function summarizeStudies(
  studies: Study[],
  memberships: Membership[],
  animalIds: Set<string>,
): StudySummary[] {
  return studies.map((study) => ({
    ...study,
    animalCount: new Set(
      memberships
        .filter(
          (m) => m.study_id === study.study_id && animalIds.has(m.animal_id),
        )
        .map((m) => m.animal_id),
    ).size,
  }))
}

function readableError() {
  return new Error(
    'We couldn’t retrieve the research data. Check your connection and try again.',
  )
}

export async function getOverview(): Promise<Overview> {
  const db = await researchClient()
  const [animals, images, studies, memberships, imageCountResult] =
    await Promise.all([
      collectPages<{ animal_id: string }>(async (from, to) => {
        const { data, error } = await db
          .from('Animal')
          .select('animal_id')
          .order('animal_id')
          .range(from, to)
        if (error) throw readableError()
        return data ?? []
      }),
      collectPages<OverviewImage>(
        async (from, to) => {
          const { data, error } = await db
            .from('Image')
            .select('image_id,animal_id,img_source,image_type,label,precomputed')
            .order('image_id')
            .range(from, to)
          if (error) throw readableError()
          return data ?? []
        },
      ),
      collectPages<Study>(async (from, to) => {
        const { data, error } = await db
          .from('Studies')
          .select('study_id,study_name')
          .order('study_id')
          .range(from, to)
        if (error) throw readableError()
        return data ?? []
      }),
      collectPages<Membership>(async (from, to) => {
        const { data, error } = await db
          .from('AnimalStudiesJoin')
          .select('animal_id,study_id')
          .order('animal_id')
          .order('study_id')
          .range(from, to)
        if (error) throw readableError()
        return data ?? []
      }),
      db.from('Image').select('image_id', { count: 'exact', head: true }),
    ])
  if (imageCountResult.error || imageCountResult.count === null)
    throw readableError()
  const ids = new Set(animals.map((a) => a.animal_id))
  return {
    animalCount: ids.size,
    imageCount: imageCountResult.count,
    selectedMRIRecordCount: selectedMRIRecords(images).length,
    imagedAnimalCount: new Set(
      images
        .filter((i) => i.animal_id && ids.has(i.animal_id))
        .map((i) => i.animal_id),
    ).size,
    studyCount: studies.length,
    studies: summarizeStudies(studies, memberships, ids),
  }
}

export async function getFeaturedScan(): Promise<FeaturedScan | null> {
  const db = await researchClient()
  // This source was validated against its cloud metadata and thumbnails. All displayed characteristics come from live rows.
  const { data, error } = await db
    .from('Image')
    .select(
      'image_id,animal_id,img_source,thumbnail_l,thumbnail_f,thumbnail_r,image_type,label,vivo_status,label_image,file_type,precomputed',
    )
    .eq('img_source', 'N58361_fa')
    .order('image_id')
    .limit(1)
  if (error) throw readableError()
  const image = data?.[0] as ImageRecord | undefined
  if (!image) return null
  let animal: AnimalSummary | null = null
  if (image.animal_id) {
    const result = await db
      .from('Animal')
      .select('animal_id,genotype,sex,diet,lifestyle')
      .eq('animal_id', image.animal_id)
      .maybeSingle()
    if (result.error) throw readableError()
    animal = result.data
  }
  return { image, animal }
}
