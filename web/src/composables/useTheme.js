import { onScopeDispose, ref, watch } from 'vue'

// Same key and logic as the inline script in index.html, which applies the theme before first paint.
const STORAGE_KEY = 'dispatch-theme'
const PREFERENCES = ['light', 'dark', 'system']

const media = window.matchMedia('(prefers-color-scheme: dark)')

function readPreference() {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    return PREFERENCES.includes(stored) ? stored : 'system'
  } catch {
    return 'system'
  }
}

function writePreference(value) {
  try {
    if (value === 'system') localStorage.removeItem(STORAGE_KEY)
    else localStorage.setItem(STORAGE_KEY, value)
  } catch {
    // Storage unavailable (private mode): the choice lasts for this page only.
  }
}

// Shared across every component that calls useTheme().
const preference = ref(readPreference())

function apply() {
  const dark = preference.value === 'dark' || (preference.value === 'system' && media.matches)
  document.documentElement.classList.toggle('dark', dark)
}

export function useTheme() {
  watch(preference, value => {
    writePreference(value)
    apply()
  }, { immediate: true })

  // Follow the OS setting live while the preference is "system".
  media.addEventListener('change', apply)
  onScopeDispose(() => media.removeEventListener('change', apply))

  return { preference }
}
