<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { RegisterForm, type RegisterFormData } from '@/components/auth'
import { useAuth, useToast } from '@/composables'
import { UITitle, UIText } from '@/components/ui'

const router = useRouter()
const { register } = useAuth()
const { success: toastSuccess, error: toastError } = useToast()
const registrationError = ref('')

async function handleRegister(data: RegisterFormData): Promise<void> {
  registrationError.value = ''

  try {
    await register({
      email: data.email.trim(),
      username: data.username.trim(),
      full_name: data.fullName.trim() || null,
      password: data.password,
    })
    toastSuccess('Compte créé avec succès !')
    await router.push('/')
  } catch (error) {
    const detail =
      typeof error === 'object' &&
      error !== null &&
      'data' in error &&
      typeof error.data === 'object' &&
      error.data !== null &&
      'detail' in error.data &&
      typeof error.data.detail === 'string'
        ? error.data.detail
        : null

    if (detail === 'Email already registered') {
      registrationError.value = 'Cette adresse e-mail est déjà utilisée.'
    } else if (detail === 'Username already taken') {
      registrationError.value = "Ce nom d'utilisateur est déjà pris."
    } else {
      registrationError.value =
        detail ||
        (error instanceof Error
          ? error.message
          : 'Une erreur est survenue lors de la création du compte.')
    }
    toastError(registrationError.value)
  }
}
</script>

<template>
  <main class="min-h-screen flex flex-col justify-center py-12 sm:px-6 lg:px-8 bg-secondary/30">
    <div class="max-w-6xl mx-auto">
      <UITitle tag="h1" class="!mb-0"> Créer un compte </UITitle>
      <!-- Registration Card -->
      <div class="mt-8 sm:mx-auto sm:w-full sm:max-w-md px-4 sm:px-0">
        <div
          class="bg-dialog-bg py-8 px-6 shadow-md sm:rounded-2xl sm:px-10 border border-dialog-border"
        >
          <p v-if="registrationError" role="alert" class="mb-4 text-sm text-danger">
            {{ registrationError }}
          </p>
          <RegisterForm @submit="handleRegister" />
          <!-- Link to Login -->
          <div class="mt-6 pt-6 border-t border-dialog-border text-center">
            <UIText type="subtext">
              Vous avez déjà un compte ?
              <RouterLink
                to="/login"
                class="font-medium text-primary hover:text-primary-hover hover:underline ms-1 transition-colors"
              >
                Se connecter
              </RouterLink>
            </UIText>
          </div>
        </div>
      </div>
    </div>
  </main>
</template>
