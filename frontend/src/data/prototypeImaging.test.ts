import { describe, expect, it } from 'vitest'
import type { ImageRecord } from '../types/research'
import {
  animalMRIAvailability,
  animalMRIAvailabilityLabel,
  selectedMRIRecords,
} from './prototypeImaging'

function image(overrides: Partial<ImageRecord> = {}): ImageRecord {
  return {
    image_id: 'image-1',
    animal_id: 'animal-1',
    img_source: 'N58361_fa',
    thumbnail_l: 'left.jpg',
    thumbnail_f: 'front.jpg',
    thumbnail_r: 'right.jpg',
    image_type: 'MRI',
    label: 'FA',
    vivo_status: 'In Vivo',
    label_image: null,
    file_type: 'nii.gz',
    precomputed: true,
    ...overrides,
  }
}

describe('prototype imaging collection', () => {
  it('selects one MRI row per screened source and excludes non-MRI records', () => {
    const records = selectedMRIRecords([
      image({ image_id: 'z-duplicate' }),
      image({ image_id: 'a-original' }),
      image({ image_id: 'label', label: 'Labels' }),
      image({ image_id: 'not-precomputed', precomputed: false }),
      image({ image_id: 'not-selected', img_source: 'N00000_fa' }),
    ])

    expect(records).toHaveLength(1)
    expect(records[0].image_id).toBe('a-original')
  })

  it('does not count derived segmentation records as MRI acquisitions', () => {
    const derived = [
      image({ image_id: 'labels', label: 'Labels' }),
      image({ image_id: 'segmentation', label: 'segmentation' }),
    ]

    expect(selectedMRIRecords(derived)).toHaveLength(0)
    expect(animalMRIAvailability(derived, 'animal-1')).toBe('not-available')
  })

  it('distinguishes selected, absent, outside-collection, and unusable MRI states', () => {
    expect(animalMRIAvailability([image()], 'animal-1')).toBe('available')
    expect(animalMRIAvailability([], 'animal-1')).toBe('not-available')
    expect(
      animalMRIAvailability(
        [image({ img_source: 'N00000_fa' })],
        'animal-1',
      ),
    ).toBe('not-in-collection')
    expect(
      animalMRIAvailability(
        [image({ img_source: 'A21090607_T1map' })],
        'animal-1',
      ),
    ).toBe('visualization-unavailable')
    expect(animalMRIAvailabilityLabel('not-available')).toBe(
      'MRI not available',
    )
  })
})
