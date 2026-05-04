import { expect, test } from '@playwright/test'

const email = process.env.E2E_REVIEWER_EMAIL ?? 'reviewer@reclaim.ae'
const password = process.env.E2E_REVIEWER_PASSWORD ?? 'Reviewer123!'

async function login(page: import('@playwright/test').Page) {
  await page.goto('/login')
  await page.getByPlaceholder('reviewer@reclaim.ae').fill(email)
  await page.locator('input[type="password"]').fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  const queueHeading = page.getByRole('heading', { name: 'Prior Auth Queue' })
  const loginError = page.getByText(/invalid credentials|not found/i)
  await expect(queueHeading.or(loginError)).toBeVisible({ timeout: 25_000 })
  if (await loginError.isVisible().catch(() => false)) {
    test.skip(true, 'Login failed — set E2E_REVIEWER_EMAIL and E2E_REVIEWER_PASSWORD to a valid reviewer')
  }
  await expect(queueHeading).toBeVisible()
}

test.describe('Reviewer smoke', () => {
  test('login lands on queue', async ({ page }) => {
    await login(page)
  })

  test('submit page reachable after login', async ({ page }) => {
    await login(page)
    await page.goto('/submit')
    await expect(
      page.getByRole('heading', { name: 'Submit Prior Authorisation' }),
    ).toBeVisible({ timeout: 15_000 })
  })

  test('open first case and approve drawer', async ({ page }) => {
    await login(page)
    await page.goto('/queue', { waitUntil: 'domcontentloaded' })
    const empty = page.getByText('Queue is empty')
    const firstRow = page.locator('tbody tr.cursor-pointer').first()
    await Promise.race([
      empty.waitFor({ state: 'visible', timeout: 25_000 }),
      firstRow.waitFor({ state: 'visible', timeout: 25_000 }),
    ]).catch(() => {})
    if (await empty.isVisible().catch(() => false)) {
      test.skip(true, 'Queue empty — seed the database')
    }
    await firstRow.click()
    await expect(page.getByText('Case Detail')).toBeVisible({ timeout: 20_000 })
    const approve = page.getByRole('button', { name: 'Approve' })
    if (!(await approve.isVisible().catch(() => false))) {
      test.skip(true, 'No reviewer decision bar (case not in received/processing or no assessment)')
    }
    await approve.click()
    await expect(page.getByRole('button', { name: 'Issue authorisation' })).toBeVisible({
      timeout: 10_000,
    })
  })
})
