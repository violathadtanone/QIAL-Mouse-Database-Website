import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { ImageRecord } from '../types/research'
import { ImagingCard } from './ImagingCard'

const { useOriginalFileMetadataMock, useViewerMetadataMock } = vi.hoisted(
  () => ({
    useOriginalFileMetadataMock: vi.fn(),
    useViewerMetadataMock: vi.fn(),
  }),
)

vi.mock('../data/imagingAvailability', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../data/imagingAvailability')>()),
  useOriginalFileMetadata: useOriginalFileMetadataMock,
  useViewerMetadata: useViewerMetadataMock,
}))

const image: ImageRecord = {
  image_id: 'image-1',
  animal_id: 'M1',
  img_source: 'N58361_fa',
  thumbnail_l: 'N58361_fa_left.png',
  thumbnail_f: 'N58361_fa_mid.png',
  thumbnail_r: 'N58361_fa_right.png',
  image_type: 'MRI',
  label: 'FA',
  vivo_status: 'InVivo',
  label_image: 'N58361_chass_symmetric3_labels',
  file_type: 'nii.gz',
  precomputed: true,
  study_id: 'study-1',
}

describe('ImagingCard scan information', () => {
  beforeEach(() => {
    useOriginalFileMetadataMock.mockReturnValue({
      data: { name: 'N58361_fa.nii.gz', size: '1572864' },
      isSuccess: true,
      isPending: false,
    })
    useViewerMetadataMock.mockReturnValue({
      data: {
        info: {
          type: 'image',
          data_type: 'uint16',
          num_channels: 1,
          scales: [
            { size: [2, 3, 4], resolution: [500, 500, 1000] },
            { size: [1, 2, 2], resolution: [1000, 1000, 2000] },
          ],
        },
        normalization: { min: 0, max: 255, lower: 10, upper: 200 },
        warnings: [],
      },
      isSuccess: true,
    })
  })

  it('consolidates recorded and interactive metadata in one collapsed section', () => {
    const { container } = render(
      <MemoryRouter>
        <ImagingCard image={image} images={[image]} />
      </MemoryRouter>,
    )

    const scanInformation = document.querySelector(
      '.scan-info-accordion',
    ) as HTMLDetailsElement
    expect(scanInformation.open).toBe(false)
    expect(screen.getAllByText('Scan Information')).toHaveLength(1)
    expect(container.querySelector('.imaging-actions')).toBeInTheDocument()
    expect(
      screen.queryByRole('link', { name: 'View Record' }),
    ).not.toBeInTheDocument()
    expect(
      screen.queryByText('Selected MRI · Prototype Collection'),
    ).not.toBeInTheDocument()

    fireEvent.click(within(scanInformation).getByText('Scan Information'))

    expect(within(scanInformation).getByText('Original filename')).toBeVisible()
    expect(within(scanInformation).getByText('N58361_fa.nii.gz')).toBeVisible()
    expect(within(scanInformation).getByText('1.50 MiB')).toBeVisible()
    expect(within(scanInformation).getByText('Image identifier')).toBeVisible()
    expect(within(scanInformation).getByText('image-1')).toBeVisible()
    expect(
      within(scanInformation).getByText('Direct imaging study assignment'),
    ).toBeVisible()
    expect(within(scanInformation).getByText('study-1')).toBeVisible()
    expect(within(scanInformation).getByText('N58361_fa_mid.png')).toBeVisible()
    expect(within(scanInformation).getByText('2 × 3 × 4 voxels')).toBeVisible()
    expect(within(scanInformation).getByText('0.5 × 0.5 × 1 µm')).toBeVisible()
    expect(
      within(scanInformation).getByText('2', { selector: 'dd' }),
    ).toBeVisible()
    expect(
      within(scanInformation).getByText('image', { selector: 'dd' }),
    ).toBeVisible()
    expect(within(scanInformation).getByText('10 – 200')).toBeVisible()
  })

  it('distinguishes unavailable image normalization from segmentation normalization', () => {
    useViewerMetadataMock.mockReturnValue({
      data: {
        info: {
          type: 'image',
          scales: [{ size: [2, 3, 4], resolution: [500, 500, 1000] }],
        },
      },
      isSuccess: true,
    })
    render(
      <MemoryRouter>
        <ImagingCard image={image} images={[image]} />
      </MemoryRouter>,
    )

    const scanInformation = document.querySelector(
      '.scan-info-accordion',
    ) as HTMLDetailsElement
    fireEvent.click(within(scanInformation).getByText('Scan Information'))

    expect(within(scanInformation).getByText('Unavailable')).toBeVisible()
  })

  it('keeps an inaccessible overlay slot when no compatible segmentation exists', () => {
    const withoutSegmentation = { ...image, label_image: null }
    const { container, rerender } = render(
      <MemoryRouter>
        <ImagingCard image={image} images={[image]} />
      </MemoryRouter>,
    )

    expect(
      screen.getByRole('checkbox', {
        name: 'Include compatible segmentation overlay',
      }),
    ).toBeInTheDocument()

    rerender(
      <MemoryRouter>
        <ImagingCard image={withoutSegmentation} images={[withoutSegmentation]} />
      </MemoryRouter>,
    )

    const placeholder = container.querySelector(
      '.overlay-choice-placeholder',
    )
    expect(placeholder).toHaveAttribute('aria-hidden', 'true')
    expect(
      placeholder?.querySelector('button, input, a, [tabindex]'),
    ).toBeNull()
    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument()
  })
})
