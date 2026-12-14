<script setup lang="ts">
import { ref } from 'vue'
import { useRoute } from 'vue-router'
import {
  AssociationMemberForm,
  AssociationMemberList,
} from '@/components/associations'
import { UIButton } from '@/components/ui'
import {
  getAssociationErrorMessage,
  useAssociations,
  useToast,
  type AssociationDetail,
  type AssociationMember,
  type AssociationRole,
} from '@/composables'

const route = useRoute('/associations/[id]/')
const associationId = Number(route.params.id)
const { fetchAssociation, fetchRoles, addMember, updateMemberRole, removeMember } =
  useAssociations()
const { success: toastSuccess, error: toastError } = useToast()
const [associationResponse, rolesResponse] = await Promise.all([
  fetchAssociation(associationId),
  fetchRoles(),
])
const association = ref<AssociationDetail>(associationResponse)
const roles = ref<AssociationRole[]>(rolesResponse)
const isUpdatingMembers = ref(false)
const errorMessage = ref('')

async function refreshAssociation(): Promise<void> {
  association.value = await fetchAssociation(associationId)
}

async function handleAddMember(userId: number, roleId: number): Promise<void> {
  isUpdatingMembers.value = true
  errorMessage.value = ''
  try {
    await addMember(associationId, userId, roleId)
    await refreshAssociation()
    toastSuccess('Membre ajouté à l’association.')
  } catch (error) {
    errorMessage.value = getAssociationErrorMessage(error, 'Impossible d’ajouter ce membre.')
    toastError(errorMessage.value)
  } finally {
    isUpdatingMembers.value = false
  }
}

async function handleUpdateRole(member: AssociationMember, roleId: number): Promise<void> {
  isUpdatingMembers.value = true
  errorMessage.value = ''
  try {
    await updateMemberRole(associationId, member.user_id, roleId)
    await refreshAssociation()
    toastSuccess('Rôle du membre mis à jour.')
  } catch (error) {
    errorMessage.value = getAssociationErrorMessage(error, 'Impossible de modifier ce rôle.')
    toastError(errorMessage.value)
  } finally {
    isUpdatingMembers.value = false
  }
}

async function handleRemoveMember(member: AssociationMember): Promise<void> {
  const memberName = member.user.full_name || member.user.username
  if (!window.confirm(`Retirer ${memberName} de cette association ?`)) return

  isUpdatingMembers.value = true
  errorMessage.value = ''
  try {
    await removeMember(associationId, member.user_id)
    await refreshAssociation()
    toastSuccess('Membre retiré de l’association.')
  } catch (error) {
    errorMessage.value = getAssociationErrorMessage(error, 'Impossible de retirer ce membre.')
    toastError(errorMessage.value)
  } finally {
    isUpdatingMembers.value = false
  }
}
</script>

<template>
  <main class="min-h-screen bg-secondary/30 px-4 py-10 sm:px-6 lg:px-8">
    <div class="mx-auto max-w-5xl">
      <RouterLink to="/associations" class="text-sm font-semibold text-primary hover:underline">
        Retour aux associations
      </RouterLink>

      <header class="mt-6 flex flex-wrap items-start justify-between gap-4 rounded-3xl bg-linear-to-r from-blue-600 to-violet-600 p-8 text-white shadow-lg">
        <div>
          <p class="text-sm font-semibold uppercase tracking-wide text-blue-100">Association</p>
          <h1 class="mt-2 text-3xl font-black">{{ association.name }}</h1>
          <p v-if="association.description" class="mt-3 max-w-2xl text-blue-50">
            {{ association.description }}
          </p>
        </div>
        <RouterLink :to="`/associations/${association.id}/edit`">
          <UIButton variant="secondary">Modifier</UIButton>
        </RouterLink>
      </header>

      <section class="mt-8 rounded-2xl border border-dialog-border bg-dialog-bg p-6 shadow-sm">
        <h2 class="text-xl font-black text-slate-900">Membres et rôles</h2>
        <p class="mt-1 text-sm text-dialog-muted">
          Pour ajouter une personne, saisissez son identifiant utilisateur.
        </p>

        <p v-if="errorMessage" role="alert" class="mt-4 rounded-lg bg-red-50 p-3 text-sm font-semibold text-danger">
          {{ errorMessage }}
        </p>

        <AssociationMemberForm
          class="mt-5"
          :roles="roles"
          :is-submitting="isUpdatingMembers"
          @add="handleAddMember"
        />

        <AssociationMemberList
          class="mt-4"
          :members="association.memberships"
          :roles="roles"
          :disabled="isUpdatingMembers"
          @update-role="handleUpdateRole"
          @remove="handleRemoveMember"
        />
      </section>
    </div>
  </main>
</template>
