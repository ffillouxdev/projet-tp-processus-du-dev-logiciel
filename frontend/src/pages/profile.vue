<script setup lang="ts">
import { ref } from 'vue'
import { useAuth, type UserProfileResponse } from '@/composables'

const { isAuthenticated, fetchMyProfile } = useAuth()
const profile = ref<UserProfileResponse | null>(null)
const loadError = ref('')

if (isAuthenticated.value) {
  try {
    profile.value = await fetchMyProfile()
  } catch (error) {
    loadError.value =
      error instanceof Error ? error.message : 'Impossible de charger votre profil.'
  }
}

const statusLabels: Record<string, { label: string; color: string }> = {
  ongoing: { label: 'En cours', color: 'bg-sky-100 text-sky-800' },
  finished: { label: 'Terminé', color: 'bg-violet-100 text-violet-800' },
}

function formatDate(date: string | null): string | null {
  if (!date) return null
  return new Intl.DateTimeFormat('fr-FR', { dateStyle: 'medium' }).format(new Date(date))
}
</script>

<template>
  <main class="min-h-screen bg-secondary/30 px-4 py-10 sm:px-6 lg:px-8">
    <div class="mx-auto max-w-6xl">
      <RouterLink to="/" class="text-sm font-semibold text-primary hover:underline">
        Retour aux tournois
      </RouterLink>

      <div
        v-if="!isAuthenticated"
        class="mt-6 rounded-xl border border-dialog-border bg-dialog-bg p-8 text-center"
      >
        <p class="text-sm font-medium text-dialog-muted">
          Connectez-vous pour consulter votre profil et vos statistiques.
        </p>
        <RouterLink
          to="/login"
          class="mt-4 inline-flex items-center rounded-lg bg-primary px-4 py-2 text-sm font-bold text-white shadow-sm transition-colors hover:bg-primary-hover"
        >
          Se connecter
        </RouterLink>
      </div>

      <p v-else-if="loadError" role="alert" class="mt-6 text-sm font-semibold text-danger">
        {{ loadError }}
      </p>

      <template v-else-if="profile">
        <header class="mt-6 rounded-3xl bg-linear-to-r from-blue-600 to-violet-600 p-8 text-white shadow-lg">
          <p class="text-sm font-semibold uppercase tracking-wide text-blue-100">Profil joueur</p>
          <h1 class="mt-2 text-3xl font-black sm:text-4xl">
            {{ profile.user.full_name || profile.user.username }}
          </h1>
          <p class="mt-1 text-sm text-blue-100">
            @{{ profile.user.username }} · {{ profile.user.email }}
          </p>
        </header>

        <!-- Statistics -->
        <section class="mt-8" aria-labelledby="stats-title">
          <h2 id="stats-title" class="mb-4 text-2xl font-black text-slate-900">
            Statistiques globales
          </h2>
          <div class="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <div class="rounded-2xl border border-dialog-border bg-dialog-bg p-5 shadow-sm">
              <p class="text-xs font-semibold uppercase tracking-wide text-dialog-muted">
                Matchs joués
              </p>
              <p class="mt-2 text-3xl font-black text-slate-900">
                {{ profile.stats.matches_played }}
              </p>
            </div>
            <div class="rounded-2xl border border-dialog-border bg-dialog-bg p-5 shadow-sm">
              <p class="text-xs font-semibold uppercase tracking-wide text-dialog-muted">
                Victoires
              </p>
              <p class="mt-2 text-3xl font-black text-emerald-600">
                {{ profile.stats.wins }}
              </p>
            </div>
            <div class="rounded-2xl border border-dialog-border bg-dialog-bg p-5 shadow-sm">
              <p class="text-xs font-semibold uppercase tracking-wide text-dialog-muted">
                Ratio de victoires
              </p>
              <p class="mt-2 text-3xl font-black text-primary">
                {{ profile.stats.win_rate }} %
              </p>
            </div>
            <div class="rounded-2xl border border-dialog-border bg-dialog-bg p-5 shadow-sm">
              <p class="text-xs font-semibold uppercase tracking-wide text-dialog-muted">
                Tournois remportés
              </p>
              <p class="mt-2 text-3xl font-black text-amber-600">
                {{ profile.stats.tournaments_won }}
              </p>
            </div>
          </div>
        </section>

        <!-- Participated Tournaments -->
        <section class="mt-8" aria-labelledby="participated-title">
          <h2 id="participated-title" class="mb-4 text-2xl font-black text-slate-900">
            Tournois participés
          </h2>
          <div
            v-if="!profile.participated_tournaments.length"
            class="rounded-xl border border-dialog-border bg-dialog-bg p-6 text-center text-sm text-dialog-muted"
          >
            Vous n'avez encore participé à aucun tournoi en cours ou terminé.
          </div>
          <div v-else class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <RouterLink
              v-for="t in profile.participated_tournaments"
              :key="t.id"
              :to="`/tournaments/${t.id}`"
              class="block rounded-2xl border border-dialog-border bg-dialog-bg p-5 shadow-sm transition-shadow hover:shadow-md"
            >
              <div class="flex items-start justify-between gap-2">
                <h3 class="font-bold text-slate-900">{{ t.name }}</h3>
                <span
                  :class="[
                    'shrink-0 rounded-full px-2.5 py-0.5 text-xs font-bold',
                    statusLabels[t.status]?.color ?? 'bg-slate-100 text-slate-700',
                  ]"
                >
                  {{ statusLabels[t.status]?.label ?? t.status }}
                </span>
              </div>
              <p class="mt-1 text-xs text-dialog-muted">{{ t.association_name }}</p>
              <p v-if="formatDate(t.start_date)" class="mt-2 text-xs text-slate-500">
                Début : {{ formatDate(t.start_date) }}
              </p>
              <p
                v-if="t.winner_id === profile.user.id"
                class="mt-2 text-xs font-bold text-amber-600"
              >
                🏆 Vainqueur du tournoi
              </p>
            </RouterLink>
          </div>
        </section>

        <!-- Organized Tournaments -->
        <section class="mt-8" aria-labelledby="organized-title">
          <h2 id="organized-title" class="mb-4 text-2xl font-black text-slate-900">
            Tournois organisés
          </h2>
          <div
            v-if="!profile.organized_tournaments.length"
            class="rounded-xl border border-dialog-border bg-dialog-bg p-6 text-center text-sm text-dialog-muted"
          >
            Vous n'avez organisé aucun tournoi en cours ou terminé.
          </div>
          <div v-else class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <RouterLink
              v-for="t in profile.organized_tournaments"
              :key="t.id"
              :to="`/tournaments/${t.id}`"
              class="block rounded-2xl border border-dialog-border bg-dialog-bg p-5 shadow-sm transition-shadow hover:shadow-md"
            >
              <div class="flex items-start justify-between gap-2">
                <h3 class="font-bold text-slate-900">{{ t.name }}</h3>
                <span
                  :class="[
                    'shrink-0 rounded-full px-2.5 py-0.5 text-xs font-bold',
                    statusLabels[t.status]?.color ?? 'bg-slate-100 text-slate-700',
                  ]"
                >
                  {{ statusLabels[t.status]?.label ?? t.status }}
                </span>
              </div>
              <p class="mt-1 text-xs text-dialog-muted">{{ t.association_name }}</p>
              <p v-if="formatDate(t.start_date)" class="mt-2 text-xs text-slate-500">
                Début : {{ formatDate(t.start_date) }}
              </p>
            </RouterLink>
          </div>
        </section>
      </template>
    </div>
  </main>
</template>
