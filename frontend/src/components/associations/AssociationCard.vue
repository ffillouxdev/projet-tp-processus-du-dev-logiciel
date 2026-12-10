<script setup lang="ts">
import type { Association } from '@/composables'

defineProps<{
  association: Association
}>()
</script>

<template>
  <RouterLink
    :to="`/associations/${association.id}`"
    class="block rounded-2xl border border-dialog-border bg-dialog-bg p-6 shadow-sm transition hover:-translate-y-0.5 hover:border-primary/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
  >
    <h2 class="text-xl font-bold text-slate-900">{{ association.name }}</h2>
    <p class="mt-2 text-sm text-dialog-muted">
      {{ association.description || 'Aucune description.' }}
    </p>
    <span class="mt-5 inline-block text-sm font-semibold text-primary">Voir les détails →</span>
  </RouterLink>
</template>
