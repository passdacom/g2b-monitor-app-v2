import { fireEvent, render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'
import { ThemeProvider, useTheme } from '../lib/theme'
function Toggle() {
  const { theme, setTheme } = useTheme()
  return <button onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}>{theme}</button>
}
it('applies and persists the selected theme across mounts', () => {
  const view = render(
    <ThemeProvider>
      <Toggle />
    </ThemeProvider>,
  )
  expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
  fireEvent.click(screen.getByRole('button', { name: 'dark' }))
  expect(document.documentElement).toHaveAttribute('data-theme', 'light')
  expect(localStorage.getItem('g2b_theme')).toBe('light')
  view.unmount()
  render(
    <ThemeProvider>
      <Toggle />
    </ThemeProvider>,
  )
  fireEvent.click(screen.getByRole('button', { name: 'light' }))
  expect(localStorage.getItem('g2b_theme')).toBe('dark')
})
