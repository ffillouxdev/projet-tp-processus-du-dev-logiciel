<script setup lang="ts">
import AssociationCard from './AssociationCard.vue'
import type { Association } from '@/composables'

defineProps<{
  associations: Association[]
}>()
</script>

<template>
  <div v-if="associations.length" class="grid gap-4 md:grid-cols-2">
    <AssociationCard
      v-for="association in associations"
      :key="association.id"
      :association="association"
    />
  </div>
  <p
    v-else
    class="rounded-2xl border-2 border-dashed border-dialog-border bg-dialog-bg p-8 text-center text-sm text-dialog-muted"
  >
    Aucune association pour le moment.
  </p>
</template>
