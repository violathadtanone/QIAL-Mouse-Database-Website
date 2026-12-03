import { researchClient } from './supabaseClient'
export const measurementTables = {
  MWM: {title:'Morris water maze',fields:['MWM_id','trial','stage','test','duration','distance','mean_speed','ne_time','ne_distance','nw_time','nw_distance','se_time','se_distance','sw_time','sw_distance'],order:'MWM_id'},
  NOR: {title:'Novel object recognition',fields:['NOR_id','stage','trial','date','treatment','distance','time_freezing','time_mobile','recognition_index'],order:'NOR_id'},
  FC: {title:'Fear conditioning',fields:['FC_id','component_id','experiment','trial','box','freeze_count','time_freezing','pct_total_time_freezing','pct_component_time_freezing'],order:'FC_id'},
  Metadata: {title:'Regional anatomical measurements',fields:['metadata_id','type','roi','mouse_region','abbreviation','hemisphere','voxels','volume_mm3'],order:'metadata_id'},
} as const
export type MeasurementTable = keyof typeof measurementTables
export async function animalCharacteristics(animalId:string) {
  const db=await researchClient(), result=await db.from('Animal').select('*').eq('animal_id',animalId).maybeSingle()
  if(result.error)throw new Error('Animal characteristics could not be retrieved.')
  return result.data as Record<string,unknown>|null
}
export async function animalMeasurements(table:MeasurementTable,animalId:string,page:number) {
  const db=await researchClient(),spec=measurementTables[table]
  const result=await db.from(table).select(['animal_id',...spec.fields].join(','),{count:'exact'}).eq('animal_id',animalId).order(spec.order).range((page-1)*25,page*25-1)
  if(result.error)throw new Error('The selected measurements could not be retrieved. Please retry.')
  return {rows:(result.data??[]) as unknown as Record<string,unknown>[],count:result.count??0}
}
export async function measurementChildren(table:'Metadata Chunks'|'NOR Objects'|'FC Component',id:string) {
  const db=await researchClient()
  const spec=table==='Metadata Chunks'?{key:'metadata_id',order:'prefix'}:table==='NOR Objects'?{key:'NOR_id',order:'object'}:{key:'component_id',order:'component_id'}
  const result=await db.from(table).select('*').eq(spec.key,id).order(spec.order).limit(100)
  if(result.error)throw new Error('Associated measurement details could not be retrieved.')
  return (result.data??[]) as Record<string,unknown>[]
}
