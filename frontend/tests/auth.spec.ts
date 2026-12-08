import { randomInt, randomUUID } from 'node:crypto'
import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

const emulator = 'http://127.0.0.1:9099'

async function checkAccount(page: Page) {
  await page.getByRole('link', { name: 'Account' }).click()
  await expect(page.getByRole('heading', { name: 'Your account' })).toBeVisible()
  await expect(page.getByRole('status')).toHaveText('Session verified')
}

test('protects routes and rejects unauthenticated or invalid API sessions', async ({ page, request }) => {
  await page.goto('/account', { waitUntil: 'commit' })
  await expect(page).toHaveURL(/\/sign-in$/)
  const anonymous = await request.get('/api/me')
  expect(anonymous.status()).toBe(401)
  expect(anonymous.headers()['www-authenticate']).toBe('Bearer')
  const invalid = await request.get('/api/me', { headers: { Authorization: 'Bearer invalid' } })
  expect(invalid.status()).toBe(401)
  await page.goto('/service-status', { waitUntil: 'commit' })
  await expect(page.getByRole('heading', { name: 'Service status', exact: true })).toBeVisible()
})

test('registers, verifies the Firebase token, restores the session, signs out, and signs in', async ({ page }) => {
  const email = `trace-${randomUUID()}@example.test`
  const password = 'Demo-only-Password1!'
  await page.goto('/account', { waitUntil: 'commit' })
  await page.getByRole('group', { name: 'Sign-in method' }).getByRole('button', { name: 'Create account' }).click()
  await page.getByLabel('Email', { exact: true }).fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByLabel('Confirm password').fill('DifferentPassword1!')
  await page.locator('form').getByRole('button', { name: 'Create account' }).click()
  await expect(page.getByRole('alert')).toHaveText('The passwords do not match.')
  await page.getByLabel('Confirm password').fill(password)
  await page.locator('form').getByRole('button', { name: 'Create account' }).click()
  await expect(page).toHaveURL(/\/account$/)
  await expect(page.getByRole('status')).toHaveText('Session verified')
  await expect(page.getByText(email, { exact: true })).toBeVisible()
  await page.reload({ waitUntil: 'commit' })
  await expect(page.getByRole('status')).toHaveText('Session verified')
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page).toHaveURL(/\/sign-in$/)
  await page.getByLabel('Email', { exact: true }).fill(email)
  await page.getByLabel('Password', { exact: true }).fill('WrongPassword1!')
  await page.locator('form').getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('alert')).toHaveText('The email or password is incorrect.')
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.locator('form').getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('status')).toHaveText('Session verified')
})

test('verifies the phone OTP and checks the resulting token', async ({ page, request }) => {
  await page.goto('/sign-in', { waitUntil: 'commit' })
  await page.getByRole('button', { name: 'Use phone' }).click()
  const number = `+1202555${randomInt(100, 200).toString().padStart(4, '0')}`
  await page.getByLabel('Phone number').fill(number)
  await page.getByRole('button', { name: 'Send code' }).click()
  const input = page.getByLabel('SMS verification code')
  await expect(input).toBeVisible()
  const codes = await request.get(`${emulator}/emulator/v1/projects/demo-trace/verificationCodes`)
  expect(codes.ok()).toBeTruthy()
  const payload: { verificationCodes: { phoneNumber: string; code: string }[] } = await codes.json()
  const verification = payload.verificationCodes.findLast((entry) => entry.phoneNumber === number)
  expect(verification).toBeDefined()
  const code = verification!.code
  await input.fill(code === '000000' ? '111111' : '000000')
  await page.getByRole('button', { name: 'Verify code' }).click()
  await expect(page.getByRole('alert')).toHaveText('That code is incorrect. Check the SMS and try again.')
  await input.fill(code)
  await page.getByRole('button', { name: 'Verify code' }).click()
  await expect(page.getByRole('heading', { name: 'Every lost item leaves a trail.' })).toBeVisible()
  await checkAccount(page)
  await expect(page.getByText(number, { exact: true })).toBeVisible()
})
