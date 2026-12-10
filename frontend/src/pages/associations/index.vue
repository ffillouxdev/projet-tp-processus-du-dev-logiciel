<script setup lang="ts">
import { ref } from 'vue'
import { AssociationList } from '@/components/associations'
import { UIButton } from '@/components/ui'
import { getAssociationErrorMessage, useAssociations, type Association } from '@/composables'

const { fetchAssociations } = useAssociations()
const associations = ref<Association[]>([])
const errorMessage = ref('')

try {
  associations.value = await fetchAssociations()
} catch (error) {
  errorMessage.value = getAssociationErrorMessage(
    error,
    'Impossible de charger les associations.',
  )
}
</script>

<template>
  <main class="min-h-screen bg-secondary/30 px-4 py-10 sm:px-6 lg:px-8">
    <div class="mx-auto max-w-6xl">
      <RouterLink to="/" class="text-sm font-semibold text-primary hover:underline">
        Retour à l’accueil
      </RouterLink>

      <header class="mt-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p class="text-sm font-semibold uppercase tracking-wide text-primary">Administration</p>
          <h1 class="mt-1 text-3xl font-black text-slate-900">Associations</h1>
          <p class="mt-2 text-sm text-dialog-muted">
            Gérez les associations et les personnes qui les organisent.
          </p>
        </div>
        <RouterLink to="/associations/create">
          <UIButton variant="primary">Créer une association</UIButton>
        </RouterLink>
      </header>

      <p v-if="errorMessage" role="alert" class="mt-6 rounded-xl bg-red-50 p-4 text-sm font-semibold text-danger">
        {{ errorMessage }}
      </p>
      <AssociationList v-else class="mt-6" :associations="associations" />
    </div>
  </main>
</template>
