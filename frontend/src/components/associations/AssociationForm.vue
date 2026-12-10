<script setup lang="ts">
import { ref, watch } from 'vue'
import { UIButton, UIInput, UITextArea } from '@/components/ui'
import type { AssociationInput } from '@/composables'

const props = withDefaults(
  defineProps<{
    initialName?: string
    initialDescription?: string | null
    submitLabel: string
    isSubmitting?: boolean
    errorMessage?: string
  }>(),
  {
    initialName: '',
    initialDescription: '',
    isSubmitting: false,
    errorMessage: '',
  },
)

const emit = defineEmits<{
  submit: [input: AssociationInput]
}>()

const name = ref(props.initialName)
const description = ref(props.initialDescription ?? '')
const validationError = ref('')

watch(
  () => [props.initialName, props.initialDescription] as const,
  ([nextName, nextDescription]) => {
    name.value = nextName
    description.value = nextDescription ?? ''
  },
)

function handleSubmit(): void {
  const trimmedName = name.value.trim()
  validationError.value = ''
  if (trimmedName.length < 2) {
    validationError.value = 'Le nom doit contenir au moins deux caractères.'
    return
  }

  emit('submit', {
    name: trimmedName,
    description: description.value.trim() || null,
  })
}
</script>

<template>
  <form class="mt-6 space-y-5" @submit.prevent="handleSubmit">
    <p v-if="errorMessage || validationError" role="alert" class="text-sm font-semibold text-danger">
      {{ errorMessage || validationError }}
    </p>

    <UIInput
      id="association-name"
      v-model="name"
      label="Nom de l’association"
      type="text"
      required
      minlength="2"
      maxlength="100"
      placeholder="Ex. Club d’échecs"
      @update:model-value="validationError = ''"
    />

    <UITextArea
      id="association-description"
      v-model="description"
      label="Description"
      rows="4"
      :maxlength="2000"
      placeholder="Présentez cette association."
    />

    <div class="flex justify-end gap-3 pt-2">
      <RouterLink to="/associations">
        <UIButton variant="ghost" type="button" :disabled="isSubmitting">
          Annuler
        </UIButton>
      </RouterLink>
      <UIButton variant="primary" type="submit" :loading="isSubmitting">
        {{ submitLabel }}
      </UIButton>
    </div>
  </form>
</template>
