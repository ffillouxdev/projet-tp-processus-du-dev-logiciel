<script setup lang="ts">
import TournamentCard from './TournamentCard.vue'
import type { Tournament } from '@/composables'

withDefaults(
  defineProps<{
    tournaments: Tournament[]
    emptyMessage?: string
  }>(),
  {
    emptyMessage: 'Aucun tournoi pour le moment. Revenez bientôt !',
  },
)
</script>

<template>
  <div v-if="tournaments.length" class="grid gap-4 md:grid-cols-2">
    <TournamentCard
      v-for="tournament in tournaments"
      :key="tournament.id"
      :tournament="tournament"
    />
  </div>
  <div
    v-else
    role="status"
    class="rounded-2xl border-2 border-dashed border-blue-200 bg-blue-50 p-8 text-center font-medium text-blue-800 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
  >
    <p>{{ emptyMessage }}</p>
    <slot name="empty-actions" />
  </div>
</template>
