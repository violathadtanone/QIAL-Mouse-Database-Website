import { expect, test } from '@playwright/test'

test('containerized database browser filters a synthetic research record', async ({
  page,
}) => {
  const requests: string[] = []
  const rows = [
    {
      animal_id: 'MOUSE-CI-001',
      genotype: 'Synthetic',
      sex: 'Not recorded',
      diet: 'Not recorded',
      lifestyle: 'Not recorded',
    },
    {
      animal_id: 'OTHER-CI-002',
      genotype: 'Synthetic control',
      sex: 'Not recorded',
      diet: 'Not recorded',
      lifestyle: 'Not recorded',
    },
  ]

  await page.route('https://ci.invalid/rest/v1/**', async (route) => {
    const request = route.request()
    requests.push(request.url())
    if (request.method() === 'OPTIONS') {
      await route.fulfill({
        status: 204,
        headers: {
          'access-control-allow-origin': '*',
          'access-control-allow-methods': 'GET, HEAD, OPTIONS',
          'access-control-allow-headers': '*',
        },
      })
      return
    }

    const filter = new URL(request.url()).searchParams.get('animal_id')
    const filteredRows = filter
      ? rows.filter((row) => row.animal_id.includes('MOUSE-CI'))
      : rows

    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      headers: {
        'access-control-allow-origin': '*',
        'access-control-expose-headers': 'content-range',
        'content-range': `0-${filteredRows.length - 1}/${filteredRows.length}`,
      },
      body: JSON.stringify(filteredRows),
    })
  })

  await page.goto('/#/database?view=tables&table=Animal')
  await expect(
    page.getByRole('heading', { name: 'Browse tables' }),
  ).toBeVisible()
  await expect(page.getByRole('cell', { name: 'MOUSE-CI-001' })).toBeVisible()
  await expect(page.getByRole('cell', { name: 'OTHER-CI-002' })).toBeVisible()

  await page
    .getByRole('searchbox', { name: 'Filter first column' })
    .fill('MOUSE-CI')
  await expect(page.getByText('1 matching rows')).toBeVisible()
  await expect(page.getByRole('cell', { name: 'MOUSE-CI-001' })).toBeVisible()
  await expect(
    page.getByRole('cell', { name: 'OTHER-CI-002' }),
  ).not.toBeVisible()
  expect(
    requests.some((url) =>
      new URL(url).searchParams.get('animal_id')?.includes('MOUSE-CI'),
    ),
  ).toBe(true)
})
