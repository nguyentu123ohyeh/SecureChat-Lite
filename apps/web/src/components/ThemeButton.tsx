import { Moon, Sun } from 'lucide-react'

export interface ThemeControls {
  theme: 'light' | 'dark'
  toggleTheme: () => void
}

export function ThemeButton({ theme, toggleTheme }: ThemeControls) {
  const label = theme === 'light' ? 'Chuyển sang giao diện tối' : 'Chuyển sang giao diện sáng'
  const Icon = theme === 'light' ? Moon : Sun

  return (
    <button type="button" className="icon-button theme-button" onClick={toggleTheme}
      aria-label={label} title={label}>
      <Icon size={19} aria-hidden="true" />
    </button>
  )
}
