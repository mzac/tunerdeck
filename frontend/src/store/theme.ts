import { create } from 'zustand'

type Theme = 'dark' | 'light'

function read(): Theme {
  try {
    const t = localStorage.getItem('td-theme')
    if (t === 'dark' || t === 'light') return t
  } catch { /* storage blocked */ }
  return window.matchMedia?.('(prefers-color-scheme: light)').matches ? 'light' : 'dark'
}

function apply(theme: Theme) {
  document.documentElement.classList.toggle('light', theme === 'light')
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', theme === 'light' ? '#ffffff' : '#0f1117')
}

const initial = read()
apply(initial)

export const useTheme = create<{ theme: Theme; toggle: () => void }>((set, get) => ({
  theme: initial,
  toggle: () => {
    const next: Theme = get().theme === 'dark' ? 'light' : 'dark'
    apply(next)
    try { localStorage.setItem('td-theme', next) } catch { /* ignore */ }
    set({ theme: next })
  },
}))
