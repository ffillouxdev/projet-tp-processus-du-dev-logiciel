<script setup lang="ts">
import { UIButton } from '@/components/ui'
import type { AssociationMember, AssociationRole } from '@/composables'

defineProps<{
  member: AssociationMember
  roles: AssociationRole[]
  disabled: boolean
}>()

const emit = defineEmits<{
  'update-role': [roleId: number]
  remove: []
}>()

function handleRoleChange(event: Event): void {
  const roleId = Number((event.target as HTMLSelectElement).value)
  if (roleId) emit('update-role', roleId)
}
</script>

<template>
  <li class="flex flex-col gap-3 py-4 sm:flex-row sm:items-center sm:justify-between">
    <div>
      <p class="font-semibold text-slate-900">
        {{ member.user.full_name || member.user.username }}
      </p>
      <p class="text-xs text-dialog-muted">
        @{{ member.user.username }} · ID {{ member.user_id }}
      </p>
    </div>
    <div class="flex items-center gap-3">
      <label class="sr-only" :for="`member-role-${member.user_id}`">Rôle du membre</label>
      <select
        :id="`member-role-${member.user_id}`"
        :value="member.role_id"
        :disabled="disabled"
        class="h-10 min-w-36 rounded-md border border-input-border bg-input-bg px-3 text-sm text-input-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-50"
        @change="handleRoleChange"
      >
        <option v-for="role in roles" :key="role.id" :value="role.id">
          {{ role.name }}
        </option>
      </select>
      <UIButton
        variant="danger"
        size="sm"
        :disabled="disabled"
        @click="emit('remove')"
      >
        Retirer
      </UIButton>
    </div>
  </li>
</template>
