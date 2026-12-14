<script setup lang="ts">
import { computed } from 'vue'
import {
  SingleEliminationBracket,
  type SingleEliminationMatch,
  type SingleEliminationMatches,
} from '@/components/brackets'
import type { TournamentBracketMatch, TournamentFormat } from '@/composables'

const props = withDefaults(
  defineProps<{
    matches?: TournamentBracketMatch[]
    format?: TournamentFormat
    isMatchInteractive?: (match: TournamentBracketMatch) => boolean
  }>(),
  {
    matches: () => [],
    format: 'single_elimination',
    isMatchInteractive: () => false,
  },
)

const emit = defineEmits<{
  (e: 'selectMatch', match: TournamentBracketMatch): void
}>()

function checkMatchInteractive(matchId: string | number): boolean {
  const match = props.matches.find((m) => m.id === matchId)
  if (!match) return false
  return props.isMatchInteractive(match)
}

function handleSelectMatch(matchId: string | number) {
  const match = props.matches.find((m) => m.id === matchId)
  if (match) {
    emit('selectMatch', match)
  }
}

function toSingleElimMatches(list: TournamentBracketMatch[]): SingleEliminationMatches {
  return list.map((match): SingleEliminationMatch => {
    const [firstPlayer, secondPlayer] = match.players

    return {
      id: match.id,
      round: match.round,
      status: match.status,
      players: [
        {
          ...firstPlayer,
          id: firstPlayer.id ?? `${match.id}-player-1`,
          score: firstPlayer.score ?? undefined,
        },
        {
          ...secondPlayer,
          id: secondPlayer.id ?? `${match.id}-player-2`,
          score: secondPlayer.score ?? undefined,
        },
      ],
    }
  })
}

const isDoubleElimination = computed(
  () =>
    props.format === 'double_elimination' ||
    props.matches.some((m) => m.bracket_type === 'losers' || m.bracket_type === 'grand_final'),
)

const bracketMatches = computed<SingleEliminationMatches>(() => toSingleElimMatches(props.matches))

const winnersMatches = computed<SingleEliminationMatches>(() =>
  toSingleElimMatches(props.matches.filter((m) => !m.bracket_type || m.bracket_type === 'winners')),
)

const losersMatches = computed<SingleEliminationMatches>(() =>
  toSingleElimMatches(props.matches.filter((m) => m.bracket_type === 'losers')),
)

const grandFinalMatches = computed<SingleEliminationMatches>(() =>
  toSingleElimMatches(props.matches.filter((m) => m.bracket_type === 'grand_final')),
)
</script>

<template>
  <div v-if="isDoubleElimination && props.matches.length" class="space-y-6">
    <div>
      <h3 class="mb-2 text-xs font-bold uppercase tracking-wider text-primary">
        🏆 Bracket des gagnants (Winners Bracket)
      </h3>
      <SingleEliminationBracket
        :matches="winnersMatches"
        :is-match-interactive="checkMatchInteractive"
        @select-match="handleSelectMatch"
      />
    </div>

    <div v-if="losersMatches.length">
      <h3 class="mb-2 text-xs font-bold uppercase tracking-wider text-amber-600 dark:text-amber-400">
        🔄 Bracket des perdants (Loser Bracket)
      </h3>
      <SingleEliminationBracket
        :matches="losersMatches"
        :is-match-interactive="checkMatchInteractive"
        @select-match="handleSelectMatch"
      />
    </div>

    <div v-if="grandFinalMatches.length">
      <h3 class="mb-2 text-xs font-bold uppercase tracking-wider text-violet-600 dark:text-violet-400">
        👑 Grande Finale
      </h3>
      <SingleEliminationBracket
        :matches="grandFinalMatches"
        :is-match-interactive="checkMatchInteractive"
        @select-match="handleSelectMatch"
      />
    </div>
  </div>
  <SingleEliminationBracket
    v-else-if="bracketMatches.length"
    :matches="bracketMatches"
    :is-match-interactive="checkMatchInteractive"
    title="Tableau des matchs"
    @select-match="handleSelectMatch"
  />
  <p v-else class="rounded-xl border border-dashed border-dialog-border p-6 text-center text-dialog-muted">
    Le bracket sera disponible lorsque le tournoi commencera.
  </p>
</template>
