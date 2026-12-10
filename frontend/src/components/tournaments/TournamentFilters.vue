<script setup lang="ts">
import { Search } from '@lucide/vue'
import { UIInput } from '@/components/ui'
import type { TournamentStatus } from '@/composables'

const search = defineModel<string>('search', { default: '' })
const status = defineModel<TournamentStatus | null>('status', { default: null })

const statusOptions: { value: TournamentStatus | null; label: string }[] = [
  { value: null, label: 'Tous' },
  { value: 'open', label: 'Inscriptions ouvertes' },
  { value: 'ongoing', label: 'En cours' },
  { value: 'finished', label: 'Terminé' },
]
</script>

<template>
  <div class="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
    <div class="w-full lg:max-w-sm">
      <label for="tournament-search" class="sr-only">
        Rechercher un tournoi par nom ou par jeu
      </label>
      <UIInput
        id="tournament-search"
        v-model="search"
        type="search"
        :icon-left="Search"
        placeholder="Rechercher par nom ou par jeu..."
      />
    </div>

    <div role="group" aria-label="Filtrer par statut" class="flex flex-wrap gap-2">
      <button
        v-for="option in statusOptions"
        :key="option.label"
        type="button"
        :aria-pressed="status === option.value"
        :class="[
          'rounded-full border px-4 py-1.5 text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary',
          status === option.value
            ? 'border-primary bg-primary text-white'
            : 'border-dialog-border bg-dialog-bg text-input-text hover:bg-secondary/20',
        ]"
        @click="status = option.value"
      >
        {{ option.label }}
      </button>
    </div>
  </div>
</template>
