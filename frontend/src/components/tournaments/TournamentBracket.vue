<script setup lang="ts">
import { computed } from 'vue'
import {
  DoubleEliminationBracket,
  SingleEliminationBracket,
  type DoubleEliminationBracketData,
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

const doubleEliminationData = computed<DoubleEliminationBracketData>(() => {
  const winners = toSingleElimMatches(
    props.matches.filter((m) => !m.bracket_type || m.bracket_type === 'winners'),
  )
  const losers = toSingleElimMatches(props.matches.filter((m) => m.bracket_type === 'losers'))
  const grandFinalList = toSingleElimMatches(
    props.matches.filter((m) => m.bracket_type === 'grand_final'),
  )

  return {
    initialMatches: winners,
    losersMatches: losers,
    grandFinal: grandFinalList[0],
  }
})
</script>

<template>
  <DoubleEliminationBracket
    v-if="isDoubleElimination && props.matches.length"
    :bracket="doubleEliminationData"
    :is-match-interactive="checkMatchInteractive"
    title="Tableau des matchs (Double élimination)"
    @select-match="handleSelectMatch"
  />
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
