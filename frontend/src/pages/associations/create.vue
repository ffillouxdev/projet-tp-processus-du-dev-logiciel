<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { AssociationForm } from '@/components/associations'
import { getAssociationErrorMessage, useAssociations, useToast } from '@/composables'

const router = useRouter()
const { createAssociation } = useAssociations()
const { success: toastSuccess, error: toastError } = useToast()
const isSubmitting = ref(false)
const errorMessage = ref('')

async function handleSubmit(input: { name: string; description: string | null }): Promise<void> {
  isSubmitting.value = true
  errorMessage.value = ''

  try {
    const association = await createAssociation(input)
    toastSuccess('Association créée avec succès.')
    await router.push(`/associations/${association.id}`)
  } catch (error) {
    errorMessage.value = getAssociationErrorMessage(error, 'Impossible de créer l’association.')
    toastError(errorMessage.value)
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <main class="min-h-screen bg-secondary/30 px-4 py-10 sm:px-6 lg:px-8">
    <div class="mx-auto max-w-2xl">
      <RouterLink to="/associations" class="text-sm font-semibold text-primary hover:underline">
        Retour aux associations
      </RouterLink>
      <section class="mt-6 rounded-3xl border border-dialog-border bg-dialog-bg p-8 shadow-sm">
        <h1 class="text-2xl font-black text-slate-900">Créer une association</h1>
        <p class="mt-2 text-sm text-dialog-muted">
          Renseignez les informations principales de l’association.
        </p>
        <AssociationForm
          submit-label="Créer l’association"
          :is-submitting="isSubmitting"
          :error-message="errorMessage"
          @submit="handleSubmit"
        />
      </section>
    </div>
  </main>
</template>
