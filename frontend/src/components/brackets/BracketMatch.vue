<script setup lang="ts">
export interface BracketPlayer {
  id: string | number
  name: string
  score?: number
  status?: 'winner' | 'loser' | 'pending'
}

const props = withDefaults(
  defineProps<{
    players: readonly [BracketPlayer, BracketPlayer]
    status?: string
    interactive?: boolean
  }>(),
  {
    status: 'pending',
    interactive: false,
  },
)

const emit = defineEmits<{
  (e: 'click'): void
}>()

function handleClick(): void {
  if (props.interactive) {
    emit('click')
  }
}
</script>

<template>
  <article
    :class="[
      'overflow-hidden rounded-lg border border-dialog-border bg-dialog-bg shadow-sm transition-all',
      interactive
        ? 'cursor-pointer hover:border-primary/50 hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary'
        : 'cursor-default',
    ]"
    :tabindex="interactive ? 0 : undefined"
    :role="interactive ? 'button' : undefined"
    :aria-disabled="!interactive ? 'true' : undefined"
    @click="handleClick"
    @keydown.enter="handleClick"
    @keydown.space.prevent="handleClick"
  >
    <div
      v-if="status === 'disputed' || status === 'awaiting_confirmation'"
      :class="[
        'px-3 py-1 text-[10px] font-bold uppercase tracking-wider',
        status === 'disputed'
          ? 'bg-red-100 text-red-800'
          : 'bg-amber-100 text-amber-800',
      ]"
    >
      {{ status === 'disputed' ? '⚠️ Litige' : '⏳ À confirmer' }}
    </div>
    <div class="divide-y divide-dialog-border">
      <div
        v-for="player in players"
        :key="player.id"
        class="flex min-h-12 items-center gap-2 px-3 py-1.5"
        :class="{
          'bg-primary/5': player.status === 'winner',
          'opacity-55': player.status === 'loser',
        }"
      >
        <p
          class="min-w-0 flex-1 truncate text-xs font-semibold text-gray-900 dark:text-gray-100"
          :class="{ 'text-primary': player.status === 'winner' }"
        >
          {{ player.name }}
        </p>
        <span
          v-if="player.score !== undefined"
          class="min-w-4 text-center text-sm font-bold text-gray-900 dark:text-gray-100"
          :class="{ 'text-primary': player.status === 'winner' }"
        >
          {{ player.score }}
        </span>
        <span v-else-if="player.status === 'pending'" class="text-[10px] text-gray-500 dark:text-gray-400">-</span>
      </div>
    </div>
  </article>
</template>
