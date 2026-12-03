export interface Study {
  study_id: string
  study_name: string
}
export interface Membership {
  animal_id: string
  study_id: string
}
export interface AnimalSummary {
  animal_id: string
  genotype: string | null
  sex: string | null
  diet: string | null
  lifestyle: string | null
}
export interface ImageRecord {
  study_id?: string | null
  image_id: string
  animal_id: string | null
  img_source: string
  thumbnail_l: string | null
  thumbnail_f: string | null
  thumbnail_r: string | null
  image_type: string
  label: string
  vivo_status: string
  label_image: string | null
  file_type: string
  precomputed: boolean
}
export interface StudySummary extends Study {
  animalCount: number
}
export interface Overview {
  animalCount: number
  imageCount: number
  selectedMRIRecordCount: number
  imagedAnimalCount: number
  studyCount: number
  studies: StudySummary[]
}
export interface FeaturedScan {
  image: ImageRecord
  animal: AnimalSummary | null
}
