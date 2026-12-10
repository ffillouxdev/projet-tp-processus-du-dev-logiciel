<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    code?: '404' | '403' | '500' | string
    title?: string
    message?: string
    actionLabel?: string
    actionTo?: string
  }>(),
  {
    code: '404',
    title: '',
    message: '',
    actionLabel: "Retour à l'accueil",
    actionTo: '/',
  },
)

const presets: Record<string, { badge: string; title: string; message: string; icon: string }> = {
  '404': {
    badge: 'Hors-jeu · Erreur 404',
    title: "Cette arène n'existe pas",
    message:
      'Le match ou le tournoi que vous recherchez a peut-être été annulé, déplacé ou n’a jamais eu lieu.',
    icon: '🏆',
  },
  '403': {
    badge: 'Carton rouge · Erreur 403',
    title: 'Accès réservé aux officiels',
    message:
      "Vous n'avez pas les droits nécessaires pour accéder à ce vestiaire ou à ce tournoi privé.",
    icon: '🟥',
  },
  '500': {
    badge: 'Temps mort technique · Erreur 500',
    title: "L'arbitre vidéo est indisponible",
    message:
      'Un incident technique est survenu de notre côté. Veuillez réessayer dans quelques instants.',
    icon: '⏱️',
  },
}

const currentPreset = computed(
  () =>
    presets[props.code] ?? {
      badge: `Incident · Erreur ${props.code}`,
      title: 'Match interrompu',
      message: 'Une erreur inattendue est survenue.',
      icon: '⚠️',
    },
)

const displayTitle = computed(() => props.title || currentPreset.value.title)
const displayMessage = computed(() => props.message || currentPreset.value.message)
</script>

<template>
  <section
    class="relative overflow-hidden rounded-3xl border border-dialog-border bg-dialog-bg p-8 text-center shadow-lg sm:p-12"
    role="alert"
  >
    <div
      class="pointer-events-none absolute -top-24 left-1/2 h-48 w-96 -translate-x-1/2 rounded-full bg-linear-to-r from-blue-500/15 to-violet-500/15 blur-3xl"
      aria-hidden="true"
    />

    <div class="relative mx-auto max-w-lg">
      <div
        class="mx-auto flex h-20 w-20 items-center justify-center rounded-2xl bg-linear-to-br from-blue-600 to-violet-600 text-4xl shadow-md"
        aria-hidden="true"
      >
        {{ currentPreset.icon }}
      </div>

      <p
        class="mt-6 inline-block rounded-full bg-primary/10 px-4 py-1 text-xs font-bold uppercase tracking-wider text-primary"
      >
        {{ currentPreset.badge }}
      </p>

      <h1 class="mt-4 text-3xl font-black tracking-tight text-slate-900 sm:text-4xl">
        {{ displayTitle }}
      </h1>

      <p class="mt-3 text-sm leading-relaxed text-dialog-muted sm:text-base">
        {{ displayMessage }}
      </p>

      <div class="mt-8 flex flex-wrap items-center justify-center gap-3">
        <RouterLink
          :to="actionTo"
          class="inline-flex items-center rounded-xl bg-linear-to-r from-blue-600 to-violet-600 px-6 py-3 text-sm font-bold text-white shadow-md transition-transform hover:-translate-y-0.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
        >
          {{ actionLabel }}
        </RouterLink>
      </div>
    </div>
  </section>
</template>
