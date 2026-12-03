import type { ImageRecord } from '../types/research'

const prototypeSources = new Set([
  'N57437_fa',
  'N57442_fa',
  'N57446_fa',
  'N57447_fa',
  'N57449_fa',
  'N57451_fa',
  'N57496_fa',
  'N57498_fa',
  'N57500_fa',
  'N57502_fa',
  'N57513_fa',
  'N57515_fa',
  'N58361_fa',
  'A21090610_T1',
  'A21090610_T1map',
  'A22090504_T1map_diastole',
  'A22011003_T1map',
  'A22020715_T1map',
  'A23011803_T1map',
  'A21100404_T1map',
  'A21100405_T1map',
  'A21100407_T1map',
  'A21100408_T1map',
  'A21100409_T1map',
  'A21100410_T1map',
  'A21100411_T1map',
  'A21100412_T1map',
  'A21100413_T1map',
  'A21100414_T1map',
  'A21100415_T1map',
  'A21100416_T1map',
  'A21112201_T1map',
  'A21112202_T1map',
  'A21112203_T1map',
  'A21112204_T1map',
  'A21112205_T1map',
  'A21112206_T1map',
  'A21112207_T1map',
  'A21112208_T1map',
  'A21112209_T1map',
  'A21112210_T1map',
  'A21112211_T1map',
  'A21112212_T1map',
  'A21112213_T1map',
  'A21112214_T1map',
  'A21112215_T1map',
])

const knownUnusableSources = new Set(['A21090607_T1map'])

export type AnimalMRIAvailability =
  | 'available'
  | 'not-available'
  | 'not-in-collection'
  | 'visualization-unavailable'

export function selectedMRIRecords(images: ImageRecord[]) {
  const selected = new Map<string, ImageRecord>()
  for (const image of images) {
    if (
      image.image_type !== 'MRI' ||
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
    (image) => image.animal_id === animalId && image.image_type === 'MRI',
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
