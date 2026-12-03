import { test, expect, type Page } from '@playwright/test'
import { mkdir } from 'node:fs/promises'
import { resolve } from 'node:path'

interface ViewerLayer {
  name: string
  type: string
  visible?: boolean
  source?: { url?: string }
  shaderControls?: { normalized?: { range: number[]; window: number[] } }
  segments?: string[]
}

interface ViewerState {
  position: number[]
  selectedLayer?: { visible?: boolean; layer?: string }
  layers: ViewerLayer[]
}

declare global {
  interface Window {
    viewer?: {
      state: {
        toJSON(): ViewerState
        restoreState(state: ViewerState): void
      }
    }
  }
}

const artifacts = resolve('../artifacts/phase3')
const output = resolve(artifacts, 'neuroglancer')

test.beforeEach(async () => {
  await mkdir(output, { recursive: true })
})

async function openFromWebsite(
  page: Page,
  source: string,
  study?: 'Alzheimer’s' | 'Cardiovascular',
) {
  await page.goto(`./#/imaging?q=${encodeURIComponent(source)}`)
  const card = page.locator(`.imaging-card[data-source="${source}"]`).first()
  await expect(card).toBeVisible()

  if (study) {
    await page
      .getByRole('combobox', { name: 'Direct imaging study' })
      .selectOption({ label: study })
    await expect(page.locator('#result-heading')).toContainText(
      /^\d+ matching imaging records$/,
    )
  }

  await expect(card.getByRole('button', { name: 'Open in Neuroglancer' })).toBeEnabled({
    timeout: 60_000,
  })

  const chunks = new Set<string>()
  page.context().on('response', (response) => {
    if (response.status() < 200 || response.status() >= 400) return
    const url = decodeURIComponent(response.url())
    const match = url.match(
      /\/precomputed\/([^/]+)\/[^?]+\/\d+-\d+_\d+-\d+_\d+-\d+/,
    )
    if (match) chunks.add(match[1])
  })

  const popupPromise = page.waitForEvent('popup', { timeout: 45_000 })
  await card.getByRole('button', { name: 'Open in Neuroglancer' }).click()
  const viewer = await popupPromise
  const errors: string[] = []
  viewer.on('pageerror', (error) => errors.push(error.message))
  await viewer.waitForURL(/neuroglancer-demo\.appspot\.com\/#!.+/, {
    timeout: 45_000,
  })
  await expect
    .poll(() => viewer.evaluate(() => Boolean(window.viewer)), {
      timeout: 45_000,
    })
    .toBe(true)
  await expect
    .poll(() => viewer.locator('canvas').count(), { timeout: 30_000 })
    .toBeGreaterThan(0)
  return { card, viewer, chunks, errors }
}

async function renderedSliceColors(viewer: Page) {
  const screenshot = await viewer.screenshot()
  return viewer.evaluate(async (base64) => {
    const image = new Image()
    image.src = `data:image/png;base64,${base64}`
    await image.decode()
    const canvas = document.createElement('canvas')
    canvas.width = image.width
    canvas.height = image.height
    const context = canvas.getContext('2d')
    if (!context) throw new Error('Could not inspect the rendered viewer screenshot.')
    context.drawImage(image, 0, 0)
    const pixels = context.getImageData(150, 150, 300, 300).data
    const colors = new Set<string>()
    for (let index = 0; index < pixels.length; index += 4) {
      colors.add(`${pixels[index]},${pixels[index + 1]},${pixels[index + 2]}`)
    }
    return colors.size
  }, screenshot.toString('base64'))
}

test('website Open action renders Alzheimer FA with its compatible segmentation', async ({
  page,
}) => {
  const { card, viewer, chunks, errors } = await openFromWebsite(
    page,
    'N58361_fa',
    'Alzheimer’s',
  )
  await expect(
    card.getByRole('checkbox', {
      name: 'Include compatible segmentation overlay',
    }),
  ).toBeChecked()
  await expect.poll(() => chunks.has('N58361_fa'), { timeout: 60_000 }).toBe(true)
  await expect
    .poll(() => chunks.has('N58361_chass_symmetric3_labels'), {
      timeout: 60_000,
    })
    .toBe(true)

  const state = await viewer.evaluate(() => window.viewer!.state.toJSON())
  expect(state.selectedLayer?.visible).toBe(true)
  expect(state.layers.map((layer) => layer.name)).toEqual([
    'N58361_fa',
    'N58361_chass_symmetric3_labels',
  ])
  expect(state.layers.every((layer) => layer.visible !== false)).toBe(true)
  expect(state.layers[0].source?.url).toBe(
    'precomputed://gs://qial-mri-data/completedfiles/azurefiles/precomputed/N58361_fa',
  )
  expect(state.layers[0].shaderControls?.normalized?.range[1]).toBeGreaterThan(0)
  expect(state.layers[1].segments?.length).toBeGreaterThan(0)
  await expect
    .poll(() => renderedSliceColors(viewer), { timeout: 30_000 })
    .toBeGreaterThan(20)
  await viewer.waitForTimeout(10_000)
  await viewer.screenshot({
    path: resolve(output, 'alzheimer-fa-segmentation.png'),
    fullPage: true,
  })

  const updated = await viewer.evaluate(() => {
    const current = window.viewer!.state.toJSON()
    current.position[2] += 12
    current.layers[1].visible = false
    current.layers[0].shaderControls!.normalized!.range[1] *= 0.9
    window.viewer!.state.restoreState(current)
    return {
      position: current.position,
      overlayVisible: current.layers[1].visible,
      upper: current.layers[0].shaderControls!.normalized!.range[1],
    }
  })
  await expect
    .poll(() =>
      viewer.evaluate(() => {
        const current = window.viewer!.state.toJSON()
        return {
          position: current.position,
          overlayVisible: current.layers[1].visible,
          upper: current.layers[0].shaderControls!.normalized!.range[1],
        }
      }),
    )
    .toEqual(updated)

  await viewer.mouse.move(260, 260)
  await viewer.mouse.wheel(0, 120)
  await expect
    .poll(() =>
      viewer.evaluate(() => window.viewer!.state.toJSON().position),
    )
    .not.toEqual(updated.position)
  expect(errors).toEqual([])
})

test('website Open action renders a recorded T1 MRI volume', async ({ page }) => {
  const { viewer, chunks, errors } = await openFromWebsite(
    page,
    'A21090610_T1',
    'Alzheimer’s',
  )
  await expect.poll(() => chunks.has('A21090610_T1'), { timeout: 60_000 }).toBe(true)
  await expect
    .poll(() => chunks.has('A21090610_invivoAPOE1_labels'), {
      timeout: 60_000,
    })
    .toBe(true)
  const state = await viewer.evaluate(() => window.viewer!.state.toJSON())
  expect(state.selectedLayer?.visible).toBe(true)
  expect(state.layers.map((layer) => layer.name)).toEqual([
    'A21090610_T1',
    'A21090610_invivoAPOE1_labels',
  ])
  expect(state.layers[0].source?.url).toContain(
    '/precomputed/A21090610_T1',
  )
  expect(state.layers[0].shaderControls?.normalized?.range[1]).toBeGreaterThan(0)
  await expect
    .poll(() => renderedSliceColors(viewer), { timeout: 30_000 })
    .toBeGreaterThan(20)
  await viewer.screenshot({
    path: resolve(output, 'alzheimer-t1.png'),
    fullPage: true,
  })
  expect(errors).toEqual([])
})

test('website Open action renders the segmentation volume by itself', async ({
  page,
}) => {
  const { viewer, chunks, errors } = await openFromWebsite(
    page,
    'N58361_chass_symmetric3_labels',
  )
  await expect
    .poll(() => chunks.has('N58361_chass_symmetric3_labels'), {
      timeout: 60_000,
    })
    .toBe(true)
  const state = await viewer.evaluate(() => window.viewer!.state.toJSON())
  expect(state.selectedLayer?.visible).toBe(true)
  expect(state.layers).toHaveLength(1)
  expect(state.layers[0].type).toBe('segmentation')
  expect(state.layers[0].visible).not.toBe(false)
  await expect
    .poll(() => renderedSliceColors(viewer), { timeout: 30_000 })
    .toBeGreaterThan(20)
  await viewer.screenshot({
    path: resolve(output, 'anatomical-segmentation.png'),
    fullPage: true,
  })
  expect(errors).toEqual([])
})

test('website Open action renders cardiovascular T1 mapping', async ({
  page,
}) => {
  const { viewer, chunks, errors } = await openFromWebsite(
    page,
    'A22090504_T1map_diastole',
    'Cardiovascular',
  )
  await expect
    .poll(() => chunks.has('A22090504_T1map_diastole'), {
      timeout: 60_000,
    })
    .toBe(true)
  await expect
    .poll(() => chunks.has('A22090504_T1map_diastole_labels'), {
      timeout: 60_000,
    })
    .toBe(true)
  const state = await viewer.evaluate(() => window.viewer!.state.toJSON())
  expect(state.selectedLayer?.visible).toBe(true)
  expect(state.layers.map((layer) => layer.name)).toEqual([
    'A22090504_T1map_diastole',
    'A22090504_T1map_diastole_labels',
  ])
  expect(state.layers[0].shaderControls?.normalized?.range[1]).toBeGreaterThan(0)
  await expect
    .poll(() => renderedSliceColors(viewer), { timeout: 30_000 })
    .toBeGreaterThan(20)
  await viewer.screenshot({
    path: resolve(output, 'cardiovascular-t1-map.png'),
    fullPage: true,
  })
  expect(errors).toEqual([])
})
