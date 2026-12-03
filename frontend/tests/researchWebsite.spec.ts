import { test, expect, type Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { mkdir, readFile, stat } from 'node:fs/promises'
import { resolve } from 'node:path'
import { gunzipSync } from 'node:zlib'

const artifacts = resolve('../artifacts/phase3')
let uncaught: string[] = []

test.beforeEach(async ({ page }) => {
  uncaught = []
  page.on('pageerror', (error) => uncaught.push(error.message))
  await mkdir(artifacts, { recursive: true })
})

test.afterEach(() => {
  expect(uncaught, 'No uncaught browser exceptions').toEqual([])
})

async function ready(page: Page) {
  await expect(page.locator('h1').first()).toBeVisible()
  const hash = new URL(page.url()).hash.slice(1)
  const [route = '/', query = ''] = hash.split('?')
  if (route === '/database' && new URLSearchParams(query).get('view') === 'tables') {
    await expect(page.getByRole('region', { name: 'Animal table' })).toBeVisible({
      timeout: 45_000,
    })
  } else if (route === '/database' || route === '/imaging') {
    await expect(page.locator('#result-heading')).toBeVisible({ timeout: 45_000 })
  } else if (route.startsWith('/animals/')) {
    await expect(page.locator('.characteristic-grid')).toBeVisible({
      timeout: 45_000,
    })
  } else if (route === '/') {
    await expect(page.locator('.stats-section')).toHaveAttribute(
      'aria-busy',
      'false',
      { timeout: 45_000 },
    )
  }
  await expect(page.locator('.skeleton')).toHaveCount(0, { timeout: 45_000 })
  await page.evaluate(() => document.fonts.ready)
}

test('homepage shows the faithful brand, verified QIAL preview, and live statistics', async ({
  page,
}) => {
  await page.goto('./#/')
  await ready(page)
  await expect(
    page.getByRole('heading', {
      name: 'Quantitative Imaging Research Database',
    }),
  ).toBeVisible()
  await expect(
    page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link'),
  ).toHaveText(['Home', 'Database', 'Imaging'])

  const logo = page.locator('.site-header .brand img')
  await expect(logo).toHaveAttribute('src', /qial-db-logo-light\.svg$/)
  await expect
    .poll(() => logo.evaluate((image) => (image as HTMLImageElement).naturalWidth))
    .toBeGreaterThan(0)
  await expect(page.locator('link[rel="icon"]')).toHaveAttribute(
    'href',
    /qial-q-favicon\.svg$/,
  )

  const preview = page.locator('.scan-preview-hero')
  await expect(preview).toHaveAttribute('data-source', 'N58361_fa')
  await expect(preview.locator('.scan-canvas img')).toHaveAttribute(
    'src',
    /n58361-fa-segmentation\.png$/,
  )
  await expect(
    preview.getByRole('button', { name: 'Segmentation overlay' }),
  ).toHaveAttribute('aria-pressed', 'true')
  await expect(preview.locator('.preview-explanation')).toContainText(
    'compatible segmentation label layer',
  )
  await expect(preview.getByRole('link', { name: 'View source imaging record' }))
    .toHaveAttribute('href', '#/imaging?q=N58361_fa')

  const statistics = page.locator('.stats-section')
  await expect(statistics).toHaveAttribute('aria-busy', 'false')
  const counts = await page.locator('.stat strong').allTextContents()
  expect(counts).toHaveLength(3)
  expect(counts.every((count) => Number(count.replaceAll(',', '')) > 0)).toBe(true)

  await page.screenshot({
    path: resolve(artifacts, 'homepage-desktop.png'),
    fullPage: true,
  })
  const secondSlice = preview.getByRole('button', { name: 'Slice View 2' })
  await secondSlice.click()
  await expect(secondSlice).toHaveAttribute('aria-pressed', 'true')
  await expect(preview.locator('.scan-canvas img')).toHaveAttribute(
    'alt',
    /Slice View 2/,
  )
})

test('logo restoration comparison shows the supplied mark, traced mark, and site usage', async ({
  page,
}) => {
  await page.goto('./#/')
  const origin = new URL(page.url()).origin
  const original = (await readFile(resolve('../qial_log0-768x478.jpg'))).toString(
    'base64',
  )
  await page.setContent(`
    <style>
      * { box-sizing: border-box; }
      body { margin: 0; padding: 28px; background: #f4f3fc; color: #171735; font: 16px sans-serif; }
      h1 { margin: 0 0 20px; font-size: 24px; }
      main { display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; }
      section { min-width: 0; }
      h2 { min-height: 42px; margin: 0; font-size: 14px; }
      .sample { display: grid; place-items: center; height: 190px; padding: 16px; background: white; }
      .sample img { display: block; width: min(100%, 210px); max-height: 150px; object-fit: contain; }
      .dark { background: #101026; }
      .footer { height: 190px; background: #211d4b; }
      .favicon img { width: 76px; height: 76px; }
    </style>
    <h1>QIAL logo restoration comparison</h1>
    <main>
      <section><h2>Original supplied logo</h2><div class="sample"><img src="data:image/jpeg;base64,${original}" alt="Original supplied QIAL logo"></div></section>
      <section><h2>Transparent traced logo</h2><div class="sample dark"><img src="${origin}/branding/qial-db-logo-light.svg" alt="Restored transparent QIAL logo"></div></section>
      <section><h2>Rendered in website header</h2><div class="sample dark"><img src="${origin}/branding/qial-db-logo-light.svg" alt="QIAL logo in dark header context"></div></section>
      <section><h2>Rendered in website footer</h2><div class="sample footer"><img src="${origin}/branding/qial-db-logo-light.svg" alt="QIAL logo in indigo footer context"></div></section>
      <section class="favicon"><h2>Q-only favicon</h2><div class="sample dark"><img src="${origin}/branding/qial-q-favicon.svg" alt="Q-only favicon"></div></section>
    </main>
  `)
  await expect(page.getByRole('img', { name: 'Original supplied QIAL logo' })).toBeVisible()
  await expect
    .poll(() =>
      page.locator('main img').evaluateAll((images) =>
        images.every((image) => (image as HTMLImageElement).naturalWidth > 0),
      ),
    )
    .toBe(true)
  await page.screenshot({
    path: resolve(artifacts, 'logo-restoration-comparison.png'),
    fullPage: true,
  })
})

test('animal filters, individual records, and bounded table pagination work', async ({
  page,
}) => {
  await page.goto('./#/database')
  await ready(page)
  await page.screenshot({
    path: resolve(artifacts, 'database-desktop.png'),
    fullPage: true,
  })

  await page.getByRole('combobox', { name: 'Genotype' }).selectOption({
    label: 'APOE44',
  })
  await expect(page.locator('#result-heading')).toContainText(
    'matching animals',
  )
  await expect(page.getByText(/Showing 1–25 of [\d,]+ records/)).toBeVisible()
  await page.getByRole('button', { name: 'Next page' }).click()
  await expect(page.getByText(/Showing 26–50 of [\d,]+ records/)).toBeVisible()
  await page.getByRole('button', { name: 'Previous page' }).click()
  await expect(page.getByText(/Showing 1–25 of [\d,]+ records/)).toBeVisible()
  const genotypeCount = Number(
    (await page.locator('#result-heading').innerText()).replace(/\D/g, ''),
  )
  expect(genotypeCount).toBeGreaterThan(0)

  const recordLink = page.getByRole('link', { name: /View record/ }).first()
  await recordLink.click()
  await expect(page).toHaveURL(/#\/animals\//)
  await expect(page.locator('.characteristic-grid')).toBeVisible()
  await expect(page.getByText('ASSOCIATED IMAGING')).toBeVisible()

  await page.goto('./#/database?view=tables')
  await expect(page.getByRole('heading', { name: 'Browse tables' })).toBeVisible()
  const table = page.getByRole('region', { name: 'Animal table' })
  await expect(table.locator('tbody tr')).toHaveCount(25)
  const firstPageFirstRow = await table.locator('tbody tr').first().innerText()
  await expect(page.getByText(/Showing 1–25 of [\d,]+ records/)).toBeVisible()
  await page.getByRole('button', { name: 'Next page' }).click()
  await expect(page.getByText(/Showing 26–50 of [\d,]+ records/)).toBeVisible()
  await expect(table.locator('tbody tr').first()).not.toHaveText(firstPageFirstRow)
  await page.screenshot({
    path: resolve(artifacts, 'browse-tables-desktop.png'),
    fullPage: true,
  })
})

test('imaging search distinguishes zero-content files and preserves original downloads', async ({
  page,
}) => {
  await page.goto('./#/imaging')
  await ready(page)
  await page.screenshot({
    path: resolve(artifacts, 'imaging-gallery-desktop.png'),
    fullPage: true,
  })
  await expect(page.getByText(/Showing 1–12 of [\d,]+ records/)).toBeVisible()
  await page.getByRole('button', { name: 'Next page' }).click()
  await expect(page.getByText(/Showing 13–24 of [\d,]+ records/)).toBeVisible()

  const search = page.getByRole('searchbox', {
    name: 'Search animal or imaging identifier',
  })
  await search.fill('A21080901_T1map')
  const unusableCard = page.locator(
    '.imaging-card[data-source="A21080901_T1map"]',
  )
  for (const index of [1, 2, 3]) {
    await unusableCard
      .getByRole('button', { name: `Slice View ${index}` })
      .click()
    await expect(
      unusableCard.getByRole('img', { name: 'Research preview unavailable' }),
    ).toContainText('Stored thumbnail contains no visible image data.')
  }

  await search.fill('A21090607_T1map')
  const emptyVolumeCard = page.locator(
    '.imaging-card[data-source="A21090607_T1map"]',
  )
  await expect(
    emptyVolumeCard.getByText(/no usable intensity range/i),
  ).toBeVisible()
  await expect(
    emptyVolumeCard.getByRole('button', { name: 'Open in Neuroglancer' }),
  ).toBeDisabled()
  await expect(
    emptyVolumeCard.getByRole('link', { name: 'Download NIfTI' }),
  ).toHaveAttribute('href', /A21090607_T1map\.nii\.gz$/)

  await search.fill('A22011003_T1map')
  const usableCard = page.locator(
    '.imaging-card[data-source="A22011003_T1map"]',
  )
  const downloadLink = usableCard.getByRole('link', { name: 'Download NIfTI' })
  const downloadPromise = page.waitForEvent('download', { timeout: 30_000 })
  await downloadLink.click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toBe('A22011003_T1map.nii.gz')
  const downloadedFile = await download.path()
  expect(downloadedFile).not.toBeNull()
  expect((await stat(downloadedFile!)).size).toBeGreaterThan(352)
  const compressed = await readFile(downloadedFile!)
  expect(compressed.subarray(0, 2)).toEqual(Buffer.from([0x1f, 0x8b]))
  const nifti = gunzipSync(compressed)
  expect(nifti.readInt32LE(0)).toBe(348)
  expect(nifti.subarray(344, 348)).toEqual(Buffer.from([0x6e, 0x2b, 0x31, 0]))
})

test('primary pages remain responsive and accessible at desktop and mobile widths', async ({
  page,
}) => {
  const routes = [
    ['/', 'home'],
    ['/database', 'database'],
    ['/database?view=tables', 'tables'],
    ['/imaging', 'imaging'],
  ] as const
  for (const [width, label] of [
    [1440, 'desktop'],
    [390, 'mobile'],
  ] as const) {
    await page.setViewportSize({ width, height: 900 })
    for (const [route, name] of routes) {
      await page.goto(`./#${route}`)
      await ready(page)
      expect(
        await page.evaluate(() => {
          const table = document.querySelector('.table-scroll')
          const documentFits =
            document.documentElement.scrollWidth <= window.innerWidth
          if (!documentFits) return false
          if (!table || table.scrollWidth <= table.clientWidth) return true
          if (getComputedStyle(table).overflowX !== 'auto') return false
          const previousScroll = table.scrollLeft
          table.scrollLeft = Math.min(50, table.scrollWidth - table.clientWidth)
          const canNavigateTable = table.scrollLeft > previousScroll
          table.scrollLeft = previousScroll
          return canNavigateTable
        }),
        `${name} ${label} horizontal overflow`,
      ).toBeTruthy()
      const results = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
        .analyze()
      expect(
        results.violations.map((violation) => ({
          id: violation.id,
          nodes: violation.nodes.map((node) => node.target),
        })),
        `${name} ${label} accessibility`,
      ).toEqual([])
    }
    if (label === 'mobile') {
      await page.goto('./#/')
      await ready(page)
      await page.screenshot({
        path: resolve(artifacts, 'homepage-mobile.png'),
        fullPage: true,
      })
      await page.goto('./#/database')
      await ready(page)
      await page.screenshot({
        path: resolve(artifacts, 'database-mobile.png'),
        fullPage: true,
      })
      await page.goto('./#/imaging')
      await ready(page)
      await page.screenshot({
        path: resolve(artifacts, 'imaging-gallery-mobile.png'),
        fullPage: true,
      })
    }
  }
})
