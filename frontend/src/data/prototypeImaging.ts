import type { ImageRecord } from '../types/research'
import prototypeManifest from './prototype_imaging_sources.json'

const prototypeSources = new Set(prototypeManifest.sources)

const knownUnusableSources = new Set(['A21090607_T1map'])
type SelectedMRIFields = Pick<
  ImageRecord,
  'image_id' | 'img_source' | 'image_type' | 'label' | 'precomputed'
>

export function isDerivedSegmentationRecord(
  image: Pick<ImageRecord, 'label'>,
): boolean {
  const label = image.label.trim().toLowerCase()
  return label === 'labels' || label === 'segmentation'
}

export type AnimalMRIAvailability =
  | 'available'
  | 'not-available'
  | 'not-in-collection'
  | 'visualization-unavailable'

export function selectedMRIRecords<T extends SelectedMRIFields>(
  images: readonly T[],
): T[] {
  const selected = new Map<string, T>()
  for (const image of images) {
    if (
      image.image_type !== 'MRI' ||
      isDerivedSegmentationRecord(image) ||
      !image.precomputed ||
      !prototypeSources.has(image.img_source)
    ) {
      continue
    }
    const previous = selected.get(image.img_source)
    if (!previous || image.image_id.localeCompare(previous.image_id) < 0) {
      selected.set(image.img_source, image)
    }
  }
  return [...selected.values()].sort((a, b) =>
    a.img_source.localeCompare(b.img_source, undefined, { numeric: true }),
  )
}

export function animalMRIAvailability(
  images: ImageRecord[],
  animalId: string,
): AnimalMRIAvailability {
  const records = images.filter(
    (image) =>
      image.animal_id === animalId &&
      image.image_type === 'MRI' &&
      !isDerivedSegmentationRecord(image),
  )
  if (!records.length) return 'not-available'
  if (selectedMRIRecords(records).length) return 'available'
  if (records.every((image) => knownUnusableSources.has(image.img_source))) {
    return 'visualization-unavailable'
  }
  return 'not-in-collection'
}

export function animalMRIAvailabilityLabel(status: AnimalMRIAvailability) {
  switch (status) {
    case 'available':
      return 'MRI available'
    case 'not-available':
      return 'MRI not available'
    case 'not-in-collection':
      return 'MRI not included in the current prototype collection'
    case 'visualization-unavailable':
      return 'MRI visualization unavailable'
  }
}
