<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { AssociationForm } from '@/components/associations'
import {
  getAssociationErrorMessage,
  useAssociations,
  useToast,
  type AssociationDetail,
} from '@/composables'

const route = useRoute('/associations/[id]/edit')
const router = useRouter()
const associationId = Number(route.params.id)
const { fetchAssociation, updateAssociation } = useAssociations()
const { success: toastSuccess, error: toastError } = useToast()
const association = ref<AssociationDetail | null>(null)
const isSubmitting = ref(false)
const errorMessage = ref('')

try {
  association.value = await fetchAssociation(associationId)
} catch (error) {
  errorMessage.value = getAssociationErrorMessage(error, 'Impossible de charger l’association.')
}

async function handleSubmit(input: { name: string; description: string | null }): Promise<void> {
  isSubmitting.value = true
  errorMessage.value = ''
  try {
    await updateAssociation(associationId, input)
    toastSuccess('Association modifiée avec succès.')
    await router.push(`/associations/${associationId}`)
  } catch (error) {
    errorMessage.value = getAssociationErrorMessage(error, 'Impossible de modifier l’association.')
    toastError(errorMessage.value)
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <main class="min-h-screen bg-secondary/30 px-4 py-10 sm:px-6 lg:px-8">
    <div class="mx-auto max-w-2xl">
      <RouterLink
        :to="`/associations/${associationId}`"
        class="text-sm font-semibold text-primary hover:underline"
      >
        Retour au détail
      </RouterLink>
      <section class="mt-6 rounded-3xl border border-dialog-border bg-dialog-bg p-8 shadow-sm">
        <h1 class="text-2xl font-black text-slate-900">Modifier l’association</h1>
        <p v-if="!association && errorMessage" role="alert" class="mt-4 text-sm font-semibold text-danger">
          {{ errorMessage }}
        </p>
        <AssociationForm
          v-else-if="association"
          :initial-name="association.name"
          :initial-description="association.description"
          submit-label="Enregistrer les modifications"
          :is-submitting="isSubmitting"
          :error-message="errorMessage"
          @submit="handleSubmit"
        />
      </section>
    </div>
  </main>
</template>
