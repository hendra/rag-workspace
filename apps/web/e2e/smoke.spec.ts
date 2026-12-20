import { test, expect } from '@playwright/test'
import path from 'path'
import fs from 'fs'

test('core flow: setup/login, create KB, upload, search/chat', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByText('RAG Workspace').first()).toBeVisible()

  // Setup if needed
  if (await page.getByText('First-run setup').isVisible().catch(() => false)) {
    await page.getByLabel('Email').fill(`e2e-${Date.now()}@example.com`)
    await page.getByLabel('Password').fill('password123')
    await page.getByLabel('Name').fill('E2E')
    await page.getByRole('button', { name: 'Create workspace' }).click()
  } else if (await page.getByLabel('Password').isVisible().catch(() => false)) {
    // If already set up, we can't guess creds; just assert login screen renders.
    await expect(page.getByRole('button', { name: 'Login' })).toBeVisible()
    return
  }

  await expect(page.getByText('Getting started')).toBeVisible({ timeout: 15000 })
  await page.getByRole('button', { name: 'Knowledge Bases' }).click()
  const kbName = `E2E KB ${Date.now()}`
  await page.getByPlaceholder('New knowledge base name').fill(kbName)
  await page.getByRole('button', { name: 'Create' }).click()
  await expect(page.getByRole('button', { name: kbName })).toBeVisible({ timeout: 15000 })
  await page.getByRole('button', { name: kbName }).click()

  const fixture = path.join(process.cwd(), 'e2e', 'fixture.txt')
  fs.writeFileSync(fixture, 'RAG Workspace E2E fixture. The password policy is documented. Citation should work.')
  await page.getByLabel('File').setInputFiles(fixture)
  await page.getByRole('button', { name: 'Upload & ingest' }).click()
  await expect(page.getByText('fixture.txt')).toBeVisible({ timeout: 20000 })

  await page.getByRole('button', { name: 'Search & Chat' }).click()
  await page.getByLabel('Question').fill('What does the fixture say?')
  await page.getByRole('button', { name: 'Ask' }).click()
  await expect(page.getByText('Answer')).toBeVisible({ timeout: 20000 })
})
