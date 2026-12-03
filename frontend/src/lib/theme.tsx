import { createContext, useContext, useLayoutEffect, useState, type ReactNode } from 'react'
import type { Theme } from './types'
const ThemeContext = createContext<{ theme: Theme; setTheme: (value: Theme) => void } | null>(null)
export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setTheme] = useState<Theme>(() => {
    try {
      return localStorage.getItem('g2b_theme') === 'light' ? 'light' : 'dark'
    } catch {
      return 'dark'
    }
  })
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme
    try {
      localStorage.setItem('g2b_theme', theme)
    } catch {
      /* Storage may be disabled. */
    }
  }, [theme])
  return <ThemeContext.Provider value={{ theme, setTheme }}>{children}</ThemeContext.Provider>
}
export function useTheme() {
  const value = useContext(ThemeContext)
  if (!value) throw new Error('ThemeProvider is required')
  return value
}
