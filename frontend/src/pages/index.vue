<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { TournamentFilters, TournamentList } from '@/components/tournaments'
import { UIButton } from '@/components/ui'
import {
  useAuth,
  useToast,
  useTournaments,
  type Tournament,
  type TournamentStatus,
  type UserMembership,
} from '@/composables'

const SEARCH_DEBOUNCE_MS = 300

const { isAuthenticated, user, logout, fetchMyMemberships } = useAuth()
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
  <main class="min-h-screen bg-secondary/30 px-4 py-8 sm:px-6 lg:px-8">
    <div class="mx-auto max-w-6xl">
      <!-- Top Navigation Bar -->
      <nav class="mb-6 flex items-center justify-between border-b border-dialog-border/40 pb-4">
        <RouterLink to="/" class="text-xl font-black tracking-tight text-slate-900">
          🏆 Tournois
        </RouterLink>
        <div class="flex items-center gap-3">
          <template v-if="isAuthenticated">
            <RouterLink
              v-if="user?.is_superuser"
              to="/associations"
              class="text-sm font-semibold text-primary hover:underline"
            >
              Associations
            </RouterLink>
            <span class="hidden text-sm font-medium text-slate-600 sm:inline">
              {{ user?.full_name || user?.username }}
            </span>
            <RouterLink
              to="/profile"
              class="inline-flex items-center rounded-lg border border-dialog-border bg-dialog-bg px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-sm transition-colors hover:bg-secondary/20 sm:text-sm"
            >
              Mon profil ({{ user?.full_name || user?.username }})
            </RouterLink>
            <UIButton variant="ghost" class="text-xs sm:text-sm" @click="handleLogout">
              Se déconnecter
            </UIButton>
          </template>
          <template v-else>
            <RouterLink
              to="/login"
              class="inline-flex items-center rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
            >
              Se connecter
            </RouterLink>
            <RouterLink
              to="/register"
              class="inline-flex items-center rounded-lg border border-dialog-border bg-dialog-bg px-4 py-2 text-sm font-semibold text-slate-700 shadow-sm transition-colors hover:bg-secondary/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
            >
              Créer un compte
            </RouterLink>
          </template>
        </div>
      </nav>

      <!-- Hero Banner -->
      <div class="rounded-3xl bg-linear-to-r from-blue-600 to-violet-600 p-8 text-white shadow-lg">
        <p class="text-sm font-semibold uppercase tracking-wide text-blue-100">Espace joueur</p>
        <h1 class="mt-2 text-3xl font-black sm:text-4xl">
          {{ isAuthenticated ? `Bonjour${user?.full_name ? ` ${user.full_name}` : ''} !` : 'Bienvenue sur la plateforme !' }}
        </h1>
        <p class="mt-2 text-blue-100">
          {{ isAuthenticated ? 'Voici vos aventures du moment.' : 'Connectez-vous pour rejoindre des tournois et suivre vos matchs en direct.' }}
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
