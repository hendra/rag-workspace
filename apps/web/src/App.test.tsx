import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { App } from './App'

describe('App', () => {
  it('renders scaffold heading', () => {
    render(<App />)
    expect(screen.getByText(/Document intelligence/i)).toBeInTheDocument()
  })
})
