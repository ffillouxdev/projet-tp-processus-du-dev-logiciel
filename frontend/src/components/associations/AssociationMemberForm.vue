<script setup lang="ts">
import { ref } from 'vue'
import { UIButton, UIInput } from '@/components/ui'
import type { AssociationRole } from '@/composables'

defineProps<{
  roles: AssociationRole[]
  isSubmitting: boolean
}>()

const emit = defineEmits<{
  add: [userId: number, roleId: number]
}>()

const userId = ref<number | ''>('')
const roleId = ref<number | ''>('')

function handleSubmit(): void {
  if (!userId.value || !roleId.value) return

  emit('add', Number(userId.value), Number(roleId.value))
}
</script>

<template>
  <form
    class="grid gap-4 rounded-xl border border-dialog-border bg-secondary/10 p-4 sm:grid-cols-[1fr_1fr_auto] sm:items-end"
    @submit.prevent="handleSubmit"
  >
    <UIInput
      id="member-user-id"
      v-model="userId"
      label="Identifiant utilisateur"
      type="number"
      min="1"
      required
      placeholder="Ex. 12"
    />
    <div>
      <label for="member-role" class="mb-1.5 block text-sm font-medium text-input-text">
        Rôle
      </label>
      <select
        id="member-role"
        v-model="roleId"
        required
        class="h-10 w-full rounded-md border border-input-border bg-input-bg px-3 text-sm text-input-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
      >
        <option value="" disabled>Sélectionner un rôle</option>
        <option v-for="role in roles" :key="role.id" :value="role.id">
          {{ role.name }}
        </option>
      </select>
    </div>
    <UIButton variant="primary" type="submit" :loading="isSubmitting" :disabled="!roles.length">
      Ajouter
    </UIButton>
  </form>
</template>
