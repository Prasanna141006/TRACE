import { randomUUID } from 'node:crypto'
import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

async function register(page: Page) {
  await page.goto('/sign-in', { waitUntil: 'commit' })
  await page.getByRole('group', { name: 'Sign-in method' }).getByRole('button', { name: 'Create account' }).click()
  await page.getByLabel('Email', { exact: true }).fill(`report-${randomUUID()}@example.test`)
  await page.getByLabel('Password', { exact: true }).fill('Demo-only-Password1!')
  await page.getByLabel('Confirm password').fill('Demo-only-Password1!')
  await page.locator('form').getByRole('button', { name: 'Create account' }).click()
  await expect(page.getByRole('heading', { name: 'Every lost item leaves a trail.' })).toBeVisible()
}

async function fillReport(page: Page, title: string) {
  await page.getByLabel('Item name').fill(title)
  await page.getByLabel('Category').selectOption('bags')
  await page.getByLabel('Colour').fill('Navy')
  await page.getByLabel('Description').fill('Canvas bag with a front pocket.')
  await page.getByLabel(/Approximate date and time/).fill('2025-03-14T16:20')
  await page.getByRole('combobox', { name: /^Level/ }).selectOption('platform')
  await page.getByLabel('Location zone').selectOption('waiting-area')
}

test('submits lost and found reports and restricts them to the reporting account', async ({ page }) => {
  const lost = 'Navy backpack'
  const found = 'Canvas shoulder bag'
  await register(page)
  await page.getByRole('link', { name: 'View my reports' }).click()
  await expect(page.getByText('You haven’t submitted any reports')).toBeVisible()
  await page.getByRole('link', { name: 'Report lost item' }).click()
  await page.getByRole('link', { name: 'Cancel' }).click()
  await expect(page).toHaveURL(/\/$/)

  await page.getByRole('link', { name: /Report a lost item/ }).click()
  await fillReport(page, lost)
  const photoPicker = page.getByLabel('Choose a photo')
  const photosEnabled = await photoPicker.count() > 0
  if (photosEnabled) {
    await photoPicker.setInputFiles({
      name: 'demo-item.png', mimeType: 'image/png',
      buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAAFElEQVR4nGNkYGhgwAaYsIoOWgkAaYgAkK2VydMAAAAASUVORK5CYII=', 'base64'),
    })
    await expect(page.getByRole('img', { name: 'Selected photo preview' })).toBeVisible()
    await page.route('**/api/reports/submissions/**', async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 400))
      await route.continue()
    }, { times: 1 })
  } else {
    await expect(page.getByText(/Photo uploads are unavailable/)).toBeVisible()
  }
  await page.getByRole('button', { name: 'Submit report' }).click()
  if (photosEnabled) {
    await expect(page.getByRole('progressbar', { name: 'Photo upload progress' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Submit report' })).toBeDisabled()
  }
  await expect(page.getByRole('heading', { name: lost })).toBeVisible()
  await expect(page.getByText('Report submitted successfully.')).toBeVisible()
  await expect(page.getByText('Lost item', { exact: true })).toBeVisible()
  const lostUrl = page.url()
  if (photosEnabled) {
    const image = page.getByRole('img', { name: 'Reported item' })
    await expect(image).toBeVisible()
    await expect.poll(() => image.evaluate((element: HTMLImageElement) => element.naturalWidth)).toBeGreaterThan(0)
  }
  await page.getByRole('button', { name: 'Mark as resolved' }).click()
  await expect(page.getByText('Report status updated.')).toBeVisible()
  await page.reload({ waitUntil: 'commit' })
  await expect(page.getByText('Resolved', { exact: true })).toBeVisible()

  await page.getByRole('link', { name: 'My reports' }).last().click()
  await page.getByRole('link', { name: 'Report found item' }).click()
  await fillReport(page, found)
  await page.getByRole('button', { name: 'Submit report' }).click()
  await expect(page.getByRole('heading', { name: found })).toBeVisible()
  await expect(page.getByText('Found item', { exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'My reports' }).last().click()
  const reports = page.getByRole('list', { name: 'Your reports' })
  await expect(reports.getByRole('listitem')).toHaveCount(2)
  await expect(reports.getByRole('listitem').first()).toContainText(found)
  await expect(reports.getByRole('listitem').last()).toContainText(lost)

  await page.getByRole('link', { name: 'Account', exact: true }).click()
  await page.getByRole('button', { name: 'Sign out' }).click()
  await register(page)
  await page.goto(lostUrl, { waitUntil: 'commit' })
  await expect(page.getByRole('alert')).toHaveText('Report not found.')
  await page.getByRole('link', { name: 'My reports' }).last().click()
  await expect(page.getByText('You haven’t submitted any reports')).toBeVisible()
})
