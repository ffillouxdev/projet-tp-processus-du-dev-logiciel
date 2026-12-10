<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { TournamentFilters, TournamentList } from '@/components/tournaments'
import { UIButton } from '@/components/ui'
import {
  useAuth,
  useTheme,
  useToast,
  useTournaments,
  type Tournament,
  type TournamentStatus,
  type UserMembership,
} from '@/composables'

const SEARCH_DEBOUNCE_MS = 300

const { isAuthenticated, user, logout, fetchMyMemberships } = useAuth()
const { isDark, toggleTheme } = useTheme()
const { success: toastSuccess } = useToast()
const { fetchVisibleTournaments } = useTournaments()
const tournaments = ref<Tournament[]>([])
const memberships = ref<UserMembership[]>([])
const loadError = ref('')
const search = ref('')
const statusFilter = ref<TournamentStatus | null>(null)

const hasActiveFilters = computed(() => Boolean(search.value.trim() || statusFilter.value))
const emptyMessage = computed(() =>
  hasActiveFilters.value
    ? 'Aucun tournoi ne correspond à vos critères de recherche.'
    : 'Aucun tournoi pour le moment. Revenez bientôt !',
)

// Only the latest request may update the list, so a slow response never overwrites a newer one.
let lastRequestId = 0

async function loadTournaments(): Promise<void> {
  const requestId = ++lastRequestId
  try {
    const result = await fetchVisibleTournaments({
      search: search.value,
      status: statusFilter.value,
    })
    if (requestId !== lastRequestId) return
    tournaments.value = result
    loadError.value = ''
  } catch (error) {
    if (requestId !== lastRequestId) return
    loadError.value =
      error instanceof Error ? error.message : 'Impossible de charger les tournois.'
  }
}

const canCreateTournament = computed(() => {
  if (!user.value) return false
  if (user.value.is_superuser) return true
  return memberships.value.some((m) =>
    ['admin', 'organizer'].includes(m.role?.name?.toLowerCase() ?? ''),
  )
})

if (isAuthenticated.value) {
  memberships.value = await fetchMyMemberships()
}

let searchTimer: ReturnType<typeof setTimeout> | undefined

watch(search, () => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(loadTournaments, SEARCH_DEBOUNCE_MS)
})
watch(statusFilter, () => {
  clearTimeout(searchTimer)
  void loadTournaments()
})
watch(isAuthenticated, () => void loadTournaments())

onBeforeUnmount(() => clearTimeout(searchTimer))

function resetFilters(): void {
  search.value = ''
  statusFilter.value = null
}

await loadTournaments()

async function handleLogout(): Promise<void> {
  await logout()
  toastSuccess('Vous avez été déconnecté avec succès.')
}
</script>

<template>
  <main class="min-h-screen bg-slate-100 px-4 py-6 transition-colors dark:bg-slate-950 sm:px-6 lg:px-8">
    <div class="mx-auto max-w-6xl">
      <!-- Top Navigation Bar -->
      <nav
        class="mb-8 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200/80 bg-white/85 px-5 py-3 shadow-sm backdrop-blur-md dark:border-slate-800 dark:bg-slate-900/85"
      >
        <RouterLink
          to="/"
          class="flex items-center gap-2 text-xl font-black tracking-tight text-slate-900 transition-opacity hover:opacity-80 dark:text-white"
        >
          <span class="flex h-9 w-9 items-center justify-center rounded-xl bg-linear-to-br from-indigo-600 to-violet-600 text-lg text-white shadow-sm">
            🏆
          </span>
          <span>Tournois</span>
        </RouterLink>
        <div class="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            class="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-slate-200 bg-slate-50 text-base text-slate-700 transition-colors hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
            :aria-label="isDark ? 'Passer en mode clair' : 'Passer en mode sombre'"
            :title="isDark ? 'Mode clair' : 'Mode sombre'"
            @click="toggleTheme"
          >
            {{ isDark ? '☀️' : '🌙' }}
          </button>
          <template v-if="isAuthenticated">
            <RouterLink
              v-if="user?.is_superuser"
              to="/associations"
              class="rounded-xl px-3 py-2 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800 sm:text-sm"
            >
              Associations
            </RouterLink>
            <RouterLink
              to="/profile"
              class="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs font-semibold text-slate-800 shadow-xs transition-colors hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 dark:hover:bg-slate-700 sm:text-sm"
            >
              <span aria-hidden="true">👤</span>
              <span>{{ user?.full_name || user?.username }}</span>
            </RouterLink>
            <UIButton variant="ghost" class="text-xs sm:text-sm" @click="handleLogout">
              Se déconnecter
            </UIButton>
          </template>
          <template v-else>
            <RouterLink
              to="/login"
              class="inline-flex items-center rounded-xl bg-linear-to-r from-indigo-600 to-blue-600 px-4 py-2 text-sm font-semibold text-white shadow-sm transition-all hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
            >
              Se connecter
            </RouterLink>
            <RouterLink
              to="/register"
              class="inline-flex items-center rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-slate-700 shadow-xs transition-colors hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
            >
              Créer un compte
            </RouterLink>
          </template>
        </div>
      </nav>

      <!-- Hero Banner -->
      <div
        class="relative overflow-hidden rounded-3xl bg-linear-to-r from-indigo-600 via-blue-600 to-violet-600 p-8 text-white shadow-xl sm:p-10"
      >
        <div
          class="pointer-events-none absolute -right-16 -top-16 h-64 w-64 rounded-full bg-white/10 blur-2xl"
          aria-hidden="true"
        />
        <span
          class="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-xs font-bold uppercase tracking-wider text-blue-50 backdrop-blur-xs"
        >
          ⚡ Compétitions en direct
        </span>
        <h1 class="mt-4 text-3xl font-black tracking-tight sm:text-4xl">
          {{ isAuthenticated ? `Bonjour${user?.full_name ? ` ${user.full_name}` : ''} !` : 'Bienvenue sur la plateforme !' }}
        </h1>
        <p class="mt-2 max-w-2xl text-sm text-blue-100 sm:text-base">
          {{ isAuthenticated ? 'Suivez vos tournois, consultez les brackets en temps réel et gérez vos matchs.' : 'Connectez-vous pour rejoindre des tournois et suivre vos matchs en direct.' }}
        </p>

        <div class="mt-6 flex flex-wrap gap-3">
          <RouterLink
            v-if="canCreateTournament"
            to="/tournaments/create"
            class="inline-flex items-center rounded-lg bg-white px-5 py-3 text-sm font-bold text-blue-700 shadow-sm transition-colors hover:bg-blue-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2 focus-visible:ring-offset-blue-600"
          >
            Créer un tournoi
          </RouterLink>
          <RouterLink
            v-if="user?.is_superuser"
            to="/associations"
            class="inline-flex items-center rounded-lg border border-white/40 bg-white/10 px-5 py-3 text-sm font-bold text-white backdrop-blur-sm transition-colors hover:bg-white/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2 focus-visible:ring-offset-blue-600"
          >
            Gérer les associations
          </RouterLink>
          <template v-if="!isAuthenticated">
            <RouterLink
              to="/login"
              class="inline-flex items-center rounded-lg bg-white px-5 py-3 text-sm font-bold text-blue-700 shadow-sm transition-colors hover:bg-blue-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2 focus-visible:ring-offset-blue-600"
            >
              Se connecter
            </RouterLink>
            <RouterLink
              to="/register"
              class="inline-flex items-center rounded-lg border border-white/40 bg-white/10 px-5 py-3 text-sm font-bold text-white backdrop-blur-sm transition-colors hover:bg-white/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2 focus-visible:ring-offset-blue-600"
            >
              Créer un compte
            </RouterLink>
          </template>
        </div>
      </div>

      <!-- Tournaments Section -->
      <section class="mt-8" aria-labelledby="tournaments-title">
        <h2 id="tournaments-title" class="mb-4 text-2xl font-black text-slate-900">
          Tournois
        </h2>

        <TournamentFilters v-model:search="search" v-model:status="statusFilter" />

        <div
          v-if="loadError"
          role="alert"
          class="rounded-xl border border-red-200 bg-red-50 p-6 text-center dark:border-red-900/50 dark:bg-red-950/20"
        >
          <p class="text-sm font-semibold text-danger">{{ loadError }}</p>
          <div v-if="isAuthenticated" class="mt-4">
            <RouterLink
              to="/login"
              class="inline-flex items-center rounded-lg bg-primary px-4 py-2 text-sm font-bold text-white shadow-sm transition-colors hover:bg-primary-hover"
            >
              Se reconnecter
            </RouterLink>
          </div>
        </div>
        <TournamentList v-else :tournaments="tournaments" :empty-message="emptyMessage">
          <template v-if="hasActiveFilters" #empty-actions>
            <UIButton variant="secondary" class="mt-4" @click="resetFilters">
              Réinitialiser les filtres
            </UIButton>
          </template>
        </TournamentList>
      </section>
    </div>
  </main>
</template>
