import { useAuth } from './useAuth'

export interface Association {
  id: number
  name: string
  description: string | null
  created_at: string
  updated_at: string
}

export interface AssociationMember {
  user_id: number
  association_id: number
  role_id: number
  joined_at: string
  user: {
    id: number
    username: string
    full_name: string | null
  }
  role: AssociationRole
}

export interface AssociationDetail extends Association {
  memberships: AssociationMember[]
}

export interface AssociationRole {
  id: number
  name: string
  description: string | null
}

export interface AssociationInput {
  name: string
  description: string | null
}

export function getAssociationErrorMessage(error: unknown, fallback: string): string {
  if (
    typeof error === 'object' &&
    error !== null &&
    'data' in error &&
    typeof error.data === 'object' &&
    error.data !== null &&
    'detail' in error.data &&
    typeof error.data.detail === 'string'
  ) {
    return error.data.detail
  }

  return error instanceof Error ? error.message : fallback
}

export function useAssociations() {
  const { fetchWithAuth } = useAuth()

  function fetchAssociations(): Promise<Association[]> {
    return fetchWithAuth<Association[]>('/associations')
  }

  function fetchAssociation(id: number): Promise<AssociationDetail> {
    return fetchWithAuth<AssociationDetail>(`/associations/${id}`)
  }

  function fetchRoles(): Promise<AssociationRole[]> {
    return fetchWithAuth<AssociationRole[]>('/roles')
  }

  function createAssociation(input: AssociationInput): Promise<Association> {
    return fetchWithAuth<Association>('/associations', {
      method: 'POST',
      body: input,
    })
  }

  function updateAssociation(id: number, input: AssociationInput): Promise<Association> {
    return fetchWithAuth<Association>(`/associations/${id}`, {
      method: 'PATCH',
      body: input,
    })
  }

  function addMember(
    associationId: number,
    userId: number,
    roleId: number,
  ): Promise<AssociationMember> {
    return fetchWithAuth<AssociationMember>(`/associations/${associationId}/members`, {
      method: 'POST',
      body: { user_id: userId, role_id: roleId },
    })
  }

  function updateMemberRole(
    associationId: number,
    userId: number,
    roleId: number,
  ): Promise<AssociationMember> {
    return fetchWithAuth<AssociationMember>(
      `/associations/${associationId}/members/${userId}`,
      {
        method: 'PATCH',
        body: { role_id: roleId },
      },
    )
  }

  function removeMember(associationId: number, userId: number): Promise<void> {
    return fetchWithAuth<void>(`/associations/${associationId}/members/${userId}`, {
      method: 'DELETE',
    })
  }

  return {
    fetchAssociations,
    fetchAssociation,
    fetchRoles,
    createAssociation,
    updateAssociation,
    addMember,
    updateMemberRole,
    removeMember,
  }
}
