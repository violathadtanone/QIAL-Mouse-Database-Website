import { expect, test } from '@playwright/test'

test('Pages assets use the repository base path and the Assistant makes no API requests', async ({
  page,
}) => {
  const requests: string[] = []
  page.on('request', (request) => requests.push(request.url()))
  await page.route('https://ci.invalid/**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  )

  await page.goto('./')
  await expect(page.getByRole('button', { name: 'Open navigation' })).toBeVisible()

  const assetRequests = requests.filter((url) =>
    new URL(url).pathname.includes('/assets/'),
  )
  expect(assetRequests.length).toBeGreaterThan(0)
  expect(
    assetRequests.every((url) =>
      new URL(url).pathname.startsWith(
        '/QIAL-Mouse-Database-Website/assets/',
      ),
    ),
  ).toBe(true)

  await page.getByRole('button', { name: 'Open navigation' }).click()
  await page.getByRole('button', { name: 'AI Assistant' }).click()
  await expect(
    page.getByRole('heading', { name: 'AI Research Assistant' }),
  ).toBeVisible()
  await expect(
    page.getByText(/unavailable in this frontend-only deployment/),
  ).toBeVisible()
  await expect(page.getByRole('textbox', { name: 'Ask about QIAL-DB data' })).toBeDisabled()
  await expect(page.locator('.assistant-send-button')).toBeDisabled()

  const apiRequests = requests.filter((url) => {
    const pathname = new URL(url).pathname
    return pathname === '/api' || pathname.startsWith('/api/')
  })
  expect(apiRequests).toEqual([])
})
