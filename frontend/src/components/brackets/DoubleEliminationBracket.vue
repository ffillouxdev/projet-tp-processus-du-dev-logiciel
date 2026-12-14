<script setup lang="ts">
import SingleEliminationBracket from './SingleEliminationBracket.vue'
import BracketMatch from './BracketMatch.vue'
import type { DoubleEliminationBracketData } from './double-elimination.types'

withDefaults(
  defineProps<{
    bracket: DoubleEliminationBracketData
    title?: string
    isMatchInteractive?: (matchId: string | number) => boolean
  }>(),
  {
    isMatchInteractive: () => false,
  },
)

const emit = defineEmits<{
  (e: 'selectMatch', matchId: string | number): void
}>()
</script>

<template>
  <section class="min-w-0" aria-label="Bracket à double élimination">
    <h2 v-if="title" class="mb-2 text-sm font-semibold text-gray-900 dark:text-gray-100">
      {{ title }}
    </h2>
    <div
      class="max-h-160 overflow-auto rounded-lg border border-dialog-border bg-secondary/20 p-5 overscroll-contain [scrollbar-width:thin] touch-pan-x touch-pan-y"
    >
      <div class="flex min-w-max items-stretch">
        <!-- Left unified tree: Winners Bracket (top) + Loser Bracket (bottom) -->
        <div class="flex flex-col justify-between gap-6">
          <div>
            <h3 class="mb-2 text-xs font-bold uppercase tracking-wider text-primary">
              🏆 Bracket des gagnants
            </h3>
            <SingleEliminationBracket
              :matches="bracket.initialMatches"
              :embedded="true"
              :is-match-interactive="isMatchInteractive"
              @select-match="emit('selectMatch', $event)"
            />
          </div>

          <div
            v-if="bracket.losersMatches.length || bracket.losersFinal"
            class="border-t border-dashed border-dialog-border pt-5"
          >
            <h3 class="mb-2 text-xs font-bold uppercase tracking-wider text-amber-600 dark:text-amber-400">
              🔄 Bracket des perdants (Loser Bracket)
            </h3>
            <div class="flex items-center gap-10">
              <SingleEliminationBracket
                v-if="bracket.losersMatches.length"
                :matches="bracket.losersMatches"
                :embedded="true"
                :is-match-interactive="isMatchInteractive"
                @select-match="emit('selectMatch', $event)"
              />
              <div v-if="bracket.losersFinal" class="w-52 shrink-0">
                <h4 class="mb-2 text-center text-xs font-bold text-gray-500 dark:text-gray-400">
                  {{ bracket.losersFinal.round || 'Finale perdants' }}
                </h4>
                <BracketMatch
                  :players="bracket.losersFinal.players"
                  :status="bracket.losersFinal.status"
                  :interactive="isMatchInteractive(bracket.losersFinal.id)"
                  @click="emit('selectMatch', bracket.losersFinal.id)"
                />
              </div>
            </div>
          </div>
        </div>

        <!-- Connector fork merging Winners Final & Losers Final into Grand Final -->
        <div
          v-if="bracket.grandFinal"
          class="flex w-12 shrink-0 items-center"
          aria-hidden="true"
        >
          <div class="h-3/5 w-6 rounded-r-lg border-y-2 border-r-2 border-dialog-border" />
          <div class="h-0.5 w-6 bg-dialog-border" />
        </div>

        <!-- Right column: Grand Final vertically centered across both trees -->
        <div
          v-if="bracket.grandFinal"
          class="flex w-56 shrink-0 flex-col justify-center"
        >
          <h3 class="mb-2 text-center text-xs font-bold uppercase tracking-wider text-violet-600 dark:text-violet-400">
            👑 {{ bracket.grandFinal.round || 'Grande Finale' }}
          </h3>
          <div class="rounded-xl ring-2 ring-amber-400/70 dark:ring-amber-500/60">
            <BracketMatch
              :players="bracket.grandFinal.players"
              :status="bracket.grandFinal.status"
              :interactive="isMatchInteractive(bracket.grandFinal.id)"
              @click="emit('selectMatch', bracket.grandFinal.id)"
            />
          </div>
        </div>
      </div>
    </div>
  </section>
</template>
