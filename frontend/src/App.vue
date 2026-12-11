<script setup lang="ts">
import { UIArenaBackground, UIToastContainer } from '@/components/ui'
</script>

<template>
  <UIArenaBackground />
  <div class="relative z-10">
    <Suspense>
      <template #default>
        <RouterView />
      </template>
      <template #fallback>
        <main class="flex min-h-screen items-center justify-center bg-transparent">
          <p class="text-dialog-muted">Chargement…</p>
        </main>
      </template>
    </Suspense>
  </div>
  <UIToastContainer />
</template>
