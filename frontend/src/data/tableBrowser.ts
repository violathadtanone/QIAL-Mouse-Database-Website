import { useQuery } from '@tanstack/react-query'
import { researchClient } from './supabaseClient'

export type PublicTableConfig = {
  table: string
  label: string
  columns: string[]
  order: string | string[]
  description: string
  available: boolean
}

// Only reviewed table fields are selectable; empty tables remain unavailable.
export const publicTableConfigs: PublicTableConfig[] = [
  { table: 'Animal', label: 'Animal', columns: ['animal_id', 'genotype', 'sex', 'diet', 'lifestyle'], order: 'animal_id', description: 'Recorded animal characteristics.', available: true },
  { table: 'AnimalStudiesJoin', label: 'Animal study memberships', columns: ['animal_id', 'study_id'], order: 'animal_id', description: 'Recorded many-to-many study memberships.', available: true },
  { table: 'Studies', label: 'Studies', columns: ['study_id', 'study_name'], order: 'study_id', description: 'Research study catalogue.', available: true },
  { table: 'Image', label: 'Image', columns: ['image_id', 'animal_id', 'img_source', 'image_type', 'label', 'vivo_status', 'file_type', 'study_id', 'label_image', 'precomputed'], order: 'image_id', description: 'Imaging records and availability metadata.', available: true },
  { table: 'MWM', label: 'Morris water maze', columns: ['animal_id', 'MWM_id', 'trial', 'stage', 'test', 'duration', 'distance', 'mean_speed', 'ne_time', 'ne_distance', 'nw_time', 'nw_distance', 'se_time', 'se_distance', 'sw_time', 'sw_distance'], order: 'MWM_id', description: 'Recorded behavioral observations.', available: true },
  { table: 'NOR', label: 'Novel object recognition', columns: ['animal_id', 'NOR_id', 'stage', 'trial', 'date', 'treatment', 'distance', 'time_freezing', 'time_mobile', 'recognition_index'], order: 'NOR_id', description: 'Recorded behavioral observations.', available: true },
  { table: 'FC', label: 'Fear conditioning', columns: ['animal_id', 'FC_id', 'component_id', 'experiment', 'trial', 'box', 'freeze_count', 'time_freezing', 'pct_total_time_freezing', 'pct_component_time_freezing'], order: 'FC_id', description: 'Recorded behavioral observations.', available: true },
  { table: 'Metadata', label: 'Regional anatomical measurements', columns: ['animal_id', 'metadata_id', 'type', 'roi', 'mouse_region', 'abbreviation', 'hemisphere', 'voxels', 'volume_mm3'], order: 'metadata_id', description: 'Recorded anatomical measurements.', available: true },
  { table: 'Gene', label: 'Gene catalogue', columns: ['gene'], order: 'gene', description: 'Recorded gene identifiers and symbols.', available: true },
  { table: 'DEG', label: 'Differential-expression comparisons', columns: ['gene', 'comparison', 'baseMean', 'log2FoldChange', 'lfcSE', 'pvalue', 'padj', 'negLog10p'], order: ['gene', 'comparison'], description: 'Group-level differential-expression comparisons; these are not individual-animal gene-expression measurements.', available: true },
  { table: 'Metadata Chunks', label: 'Anatomical measurement summaries', columns: ['prefix', 'metadata_id', 'mean', 'std', 'min', 'max', 'cov', 'nulls'], order: ['metadata_id', 'prefix'], description: 'Bounded summary statistics linked to regional anatomical measurements by metadata_id.', available: true },
  { table: 'FC Component', label: 'Fear-conditioning components', columns: ['component_name', 'component_id', 'start_time', 'duration', 'start_frame', 'duration_frames'], order: 'component_id', description: 'Component timing linked from FC.component_id.', available: true },
  { table: 'NOR Objects', label: 'Novel-object observations', columns: ['object', 'NOR_id', 'head_entries', 'head_time', 'latency_to_first_entry', 'time_mobile', 'time_immobile', 'in_zone_oriented_towards_centre', 'time_freezing', 'distance', 'average_speed', 'time_oriented_towards'], order: ['NOR_id', 'object'], description: 'Object-level observations linked to NOR records by NOR_id.', available: true },
  { table: 'FC Batch', label: 'FC Batch', columns: [], order: '', description: 'No rows are present in the supplied dataset; retained for future integration.', available: false },
  { table: 'RNAseq', label: 'RNAseq', columns: [], order: '', description: 'No rows are present in the supplied dataset; retained for future integration.', available: false },
]

export function getPublicTableConfig(table: string) {
  return publicTableConfigs.find((entry) => entry.table === table) ?? publicTableConfigs[0]
}

export async function getPublicTablePage(table: string, page: number, size: number, query = '') {
  const spec = getPublicTableConfig(table)
  if (!spec.available) throw new Error('This table is not yet available in the reviewed public browser.')
  const db = await researchClient()
  let request = db.from(spec.table).select(spec.columns.join(','), { count: 'exact' })
  for (const column of Array.isArray(spec.order) ? spec.order : [spec.order]) {
    request = request.order(column)
  }
  request = request.range((page - 1) * size, page * size - 1)
  if (query.trim()) request = request.ilike(spec.columns[0], `%${query.trim()}%`)
  const result = await request
  if (result.error) throw new Error('The selected table could not be retrieved. Please retry.')
  return { rows: (result.data ?? []) as unknown as Record<string, unknown>[], count: result.count ?? 0, columns: spec.columns }
}

export function usePublicTablePage(table: string, page: number, size: number, query: string) {
  return useQuery({ queryKey: ['public-table', table, page, size, query], queryFn: () => getPublicTablePage(table, page, size, query), enabled: getPublicTableConfig(table).available })
}
