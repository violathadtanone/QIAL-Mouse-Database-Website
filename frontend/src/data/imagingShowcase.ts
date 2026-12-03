import { researchClient } from './supabaseClient'
import type { ImageRecord } from '../types/research'

// These are selectors for real source records, not substitute research metadata.
// Captions, identifiers, modality and thumbnail filenames are always read live.
export const showcaseSources = {
  hero: 'N58361_fa',
  genetics: 'N57449_fa',
  structure: 'N60194_chass_symmetric3_labels',
  lifestyle: 'A22011003_T1map',
  quantitative: 'A22020715_T1map',
  about: 'A23011803_T1map',
  studyAlzheimer: 'N58361_fa',
  studyCardiovascular: 'A22090504_T1map_diastole',
} as const
export type ShowcasePlacement = keyof typeof showcaseSources

export async function getShowcaseImages(): Promise<
  Partial<Record<ShowcasePlacement, ImageRecord>>
> {
  const db = await researchClient()
  const { data, error } = await db
    .from('Image')
    .select(
      'image_id,animal_id,img_source,thumbnail_l,thumbnail_f,thumbnail_r,image_type,label,vivo_status,label_image,file_type,precomputed,study_id',
    )
    .in('img_source', [...new Set(Object.values(showcaseSources))])
    .order('image_id')
    .limit(50)
  if (error) throw new Error('Research previews are temporarily unavailable.')
  const result: Partial<Record<ShowcasePlacement, ImageRecord>> = {}
  for (const [placement, source] of Object.entries(showcaseSources)) {
    const image = data?.find((row) => row.img_source === source)
    if (image) result[placement as ShowcasePlacement] = image as ImageRecord
  }
  return result
}
