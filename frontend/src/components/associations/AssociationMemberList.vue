<script setup lang="ts">
import AssociationMemberItem from './AssociationMemberItem.vue'
import type { AssociationMember, AssociationRole } from '@/composables'

defineProps<{
  members: AssociationMember[]
  roles: AssociationRole[]
  disabled: boolean
}>()

const emit = defineEmits<{
  'update-role': [member: AssociationMember, roleId: number]
  remove: [member: AssociationMember]
}>()
</script>

<template>
  <ul v-if="members.length" class="divide-y divide-dialog-border">
    <AssociationMemberItem
      v-for="member in members"
      :key="member.user_id"
      :member="member"
      :roles="roles"
      :disabled="disabled"
      @update-role="emit('update-role', member, $event)"
      @remove="emit('remove', member)"
    />
  </ul>
  <p v-else class="rounded-xl border border-dashed border-dialog-border p-6 text-center text-sm text-dialog-muted">
    Aucun membre dans cette association.
  </p>
</template>
