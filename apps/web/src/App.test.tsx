import { render, screen } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import App from './App'

describe('App', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('renders setup screen when setup required', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      if (String(url).includes('/api/v1/auth/status')) {
        return new Response(JSON.stringify({ setup_required: true }), { status: 200, headers: { 'Content-Type': 'application/json' } })
      }
      return new Response(JSON.stringify({}), { status: 200, headers: { 'Content-Type': 'application/json' } })
    }))
    render(<App />)
    expect(await screen.findByText(/RAG Workspace/i)).toBeInTheDocument()
    expect(await screen.findByText(/First-run setup/i)).toBeInTheDocument()
  })
})
