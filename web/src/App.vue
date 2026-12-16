<script setup>
import { computed, onMounted, ref } from 'vue'
import { useTheme } from './composables/useTheme'

const { preference: theme } = useTheme()
// Icons: 24×24 outline paths, drawn with currentColor so they follow the button state.
const themes = [
  {
    key: 'light',
    label: 'Thème clair',
    icon: ['M8 12a4 4 0 1 0 8 0a4 4 0 1 0-8 0', 'M12 2v2', 'M12 20v2', 'm4.93 4.93 1.41 1.41', 'm17.66 17.66 1.41 1.41', 'M2 12h2', 'M20 12h2', 'm6.34 17.66-1.41 1.41', 'm19.07 4.93-1.41 1.41'],
  },
  {
    key: 'dark',
    label: 'Thème sombre',
    icon: ['M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z'],
  },
  {
    key: 'system',
    label: 'Thème du système',
    icon: ['M4 3h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z', 'M8 21h8', 'M12 17v4'],
  },
]

const query = new URLSearchParams(window.location.search)
const modes = [
  { key: 'legacy', label: 'Legacy', hint: 'Compilé avec l’app' },
  { key: 'legacy-plus', label: 'Legacy ++', hint: 'Fichier relu à chaud' },
  { key: 'targeted', label: 'OpenFeature', hint: 'Ciblage par contexte' },
]
const mode = modes.some(item => item.key === query.get('mode')) ? query.get('mode') : 'legacy'
const profile = query.get('profile') === 'qa' ? 'qa' : 'standard'
const oppositeProfile = profile === 'qa' ? 'standard' : 'qa'

const profiles = [
  { key: 'standard', label: 'Standard' },
  { key: 'qa', label: 'QA' },
]
const badge = {
  critique: ['Critique', 'bg-rose-50 text-rose-800 ring-rose-200 dark:bg-rose-950/60 dark:text-rose-200 dark:ring-rose-800/70'],
  haute: ['Haute', 'bg-amber-50 text-amber-900 ring-amber-200 dark:bg-amber-950/60 dark:text-amber-200 dark:ring-amber-800/70'],
  standard: ['Standard', 'bg-slate-100 text-slate-700 ring-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:ring-slate-700'],
}

const snapshot = ref(null)
const pending = ref(false)
const error = ref('')
const priority = computed(() => snapshot.value?.strategy === 'priority')
const criticalCount = computed(() => snapshot.value?.interventions.filter(row => row.criticality === 'critique').length)
const source = computed(() => ({
  config: 'Config compilée',
  yaml: 'Fichier YAML',
  goff: 'GO Feature Flag',
  fallback: 'Valeur de repli',
})[snapshot.value?.decision] ?? '—')
const dateFormatter = new Intl.DateTimeFormat('fr-FR', {
  hour: '2-digit',
  minute: '2-digit',
  timeZone: 'UTC',
})

function link(nextMode, nextProfile) {
  return '?' + new URLSearchParams({ mode: nextMode, profile: nextProfile })
}

const apiUrl = '/api/interventions' + link(mode, profile)

function hour(value) {
  return dateFormatter.format(new Date(value))
}

async function refresh() {
  pending.value = true
  error.value = ''

  try {
    const response = await fetch(apiUrl, { cache: 'no-store', headers: { Accept: 'application/json' } })
    if (!response.ok) throw new Error('HTTP ' + response.status)
    snapshot.value = await response.json()
  } catch (failure) {
    snapshot.value = null
    error.value = 'Impossible de lire la file des interventions (' + failure.message + ').'
  } finally {
    pending.value = false
  }
}

onMounted(refresh)
</script>

<template>
  <header class="bg-ink text-white dark:border-b dark:border-white/10">
    <div class="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-5 py-5 sm:px-8">
      <div class="flex items-center gap-3">
        <span aria-hidden="true" class="grid size-9 place-items-center rounded-lg bg-brand-300 text-lg font-bold text-ink">D</span>
        <span class="text-lg font-semibold tracking-tight">Dispatch</span>
      </div>
      <div class="flex flex-wrap items-center gap-3">
        <div role="group" aria-label="Thème" class="inline-flex gap-1 rounded-lg bg-white/10 p-1">
          <button
            v-for="item in themes"
            :key="item.key"
            type="button"
            class="grid size-8 place-items-center rounded-md text-white/75 transition-colors hover:bg-white/10 hover:text-white aria-pressed:bg-white aria-pressed:text-ink"
            :aria-label="item.label"
            :title="item.label"
            :aria-pressed="theme === item.key"
            @click="theme = item.key"
          >
            <svg aria-hidden="true" class="size-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path v-for="d in item.icon" :key="d" :d="d" />
            </svg>
          </button>
        </div>
        <a class="rounded-md border border-white/25 px-3 py-2 text-sm font-semibold hover:bg-white/10" href="/api/docs" target="_blank" rel="noopener">Documentation API</a>
      </div>
    </div>
  </header>

  <main class="mx-auto max-w-7xl px-5 py-8 sm:px-8">
    <div class="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 class="text-3xl font-bold tracking-tight text-ink sm:text-4xl dark:text-white">Interventions terrain</h1>
        <p class="mt-2 text-sm text-slate-600 dark:text-slate-400">File de traitement des demandes</p>
      </div>
      <a :href="link(mode, oppositeProfile)" target="_blank" rel="noopener" class="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-ink hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:hover:bg-slate-800">
        Ouvrir le profil {{ oppositeProfile === 'qa' ? 'QA' : 'standard' }}
      </a>
    </div>

    <div class="mb-6 grid gap-4 rounded-xl border border-slate-200 bg-white p-4 sm:flex sm:flex-wrap sm:items-end sm:gap-6 dark:border-slate-800 dark:bg-slate-900">
      <div>
        <p class="mb-1.5 text-sm font-medium text-ink dark:text-slate-200">Mode de démo</p>
        <nav aria-label="Mode de démonstration" class="inline-flex gap-1 rounded-lg bg-slate-100 p-1 dark:bg-slate-800">
          <a v-for="item in modes" :key="item.key" class="choice" :href="link(item.key, profile)" :aria-current="item.key === mode ? 'true' : undefined">
            {{ item.label }}
            <span class="block text-xs font-normal text-slate-500 dark:text-slate-400">{{ item.hint }}</span>
          </a>
        </nav>
      </div>
      <div>
        <p class="mb-1.5 text-sm font-medium text-ink dark:text-slate-200">Profil</p>
        <nav aria-label="Profil de démonstration" class="inline-flex gap-1 rounded-lg bg-slate-100 p-1 dark:bg-slate-800">
          <a v-for="item in profiles" :key="item.key" class="choice" :href="link(mode, item.key)" :aria-current="item.key === profile ? 'true' : undefined">{{ item.label }}</a>
        </nav>
      </div>
      <button class="justify-self-start rounded-md bg-brand-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-900 disabled:opacity-60 sm:ml-auto dark:bg-brand-600 dark:hover:bg-brand-700" type="button" :disabled="pending" @click="refresh">
        {{ pending ? 'Actualisation…' : 'Actualiser la file' }}
      </button>
    </div>

    <p v-if="error" role="alert" class="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900 dark:border-red-900/70 dark:bg-red-950/50 dark:text-red-200">{{ error }}</p>
    <p v-if="pending && !snapshot" role="status" class="py-6 text-sm text-slate-600 dark:text-slate-400">Chargement de la file…</p>

    <section v-if="snapshot" aria-label="Résultat de la décision" class="mb-6 grid gap-3 sm:grid-cols-3">
      <div class="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <p class="text-xs font-semibold text-slate-600 dark:text-slate-400">Règle appliquée</p>
        <p class="mt-2 text-lg font-bold text-ink dark:text-white">{{ priority ? 'Criticité et échéance' : 'Ordre d’arrivée' }}</p>
      </div>
      <div class="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <p class="text-xs font-semibold text-slate-600 dark:text-slate-400">Source de la décision</p>
        <p class="mt-2 text-lg font-bold" :class="snapshot.decision === 'fallback' ? 'text-amber-800 dark:text-amber-300' : 'text-ink dark:text-white'">{{ source }}</p>
      </div>
      <div class="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <p class="text-xs font-semibold text-slate-600 dark:text-slate-400">Interventions critiques</p>
        <p class="mt-2 text-lg font-bold tabular-nums text-ink dark:text-white">{{ criticalCount }} / {{ snapshot.interventions.length }}</p>
      </div>
    </section>

    <section v-if="snapshot" aria-labelledby="queue-title" class="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
      <div class="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-4 py-4 dark:border-slate-800">
        <h2 id="queue-title" class="font-bold text-ink dark:text-white">File de traitement</h2>
        <a :href="apiUrl" target="_blank" rel="noopener" class="rounded text-sm font-semibold text-brand-700 hover:underline dark:text-brand-300">Voir la réponse API</a>
      </div>
      <div class="overflow-x-auto" tabindex="0" role="region" aria-label="Tableau des interventions">
        <table class="w-full min-w-[680px] border-collapse">
          <thead class="bg-slate-50 dark:bg-slate-800/60">
            <tr>
              <th class="table-heading" scope="col">Rang</th>
              <th class="table-heading" scope="col">Intervention</th>
              <th class="table-heading" scope="col">Criticité</th>
              <th class="table-heading" scope="col">Reçue (UTC)</th>
              <th class="table-heading" scope="col">Échéance (UTC)</th>
              <th v-if="priority" class="table-heading" scope="col">Règle de tri</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-800">
            <tr v-for="(row, index) in snapshot.interventions" :key="row.id" class="hover:bg-slate-50/80 dark:hover:bg-slate-800/50">
              <td class="data-cell tabular-nums text-slate-500 dark:text-slate-400">{{ index + 1 }}</td>
              <th scope="row" class="data-cell text-left font-semibold text-ink dark:text-slate-100">
                {{ row.title }}
                <span class="mt-1 block text-xs font-normal text-slate-600 dark:text-slate-400">{{ row.id }} · {{ row.site }}</span>
              </th>
              <td class="data-cell">
                <span class="inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ring-1 ring-inset" :class="badge[row.criticality][1]">{{ badge[row.criticality][0] }}</span>
              </td>
              <td class="data-cell tabular-nums text-slate-700 dark:text-slate-300">{{ hour(row.receivedAt) }}</td>
              <td class="data-cell tabular-nums" :class="row.deadline ? 'text-slate-700 dark:text-slate-300' : 'font-semibold text-amber-800 dark:text-amber-300'">{{ row.deadline ? hour(row.deadline) : 'Non renseignée' }}</td>
              <td v-if="priority" class="data-cell text-slate-700 dark:text-slate-300">{{ row.reason }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </main>
</template>
