<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { TournamentBracket } from '@/components/tournaments'
import { UIButton, UIDialog } from '@/components/ui'
import {
  buildExportFilename,
  downloadBlob,
  useAuth,
  useToast,
  useTournaments,
  type TournamentExportFormat,
  type TournamentBracketMatch,
  type TournamentDetail,
  type TournamentParticipant,
  type TournamentStatus,
  type UserMembership,
} from '@/composables'

const route = useRoute('/tournaments/[id]')
const router = useRouter()
const { user, fetchMyMemberships } = useAuth()
const { success: toastSuccess, error: toastError, warning: toastWarning } = useToast()
const {
  fetchTournament,
  fetchTournamentBracket,
  updateTournament,
  deleteTournament,
  joinTournament,
  leaveTournament,
  startTournament,
  reportScore,
  resolveDispute,
  declareForfeit,
  exportTournament,
  connectTournamentWebSocket,
} = useTournaments()
const tournamentId = Number(route.params.id)
const tournament = ref<TournamentDetail | null>(null)
const bracket = ref<TournamentBracketMatch[]>([])
const loadError = ref('')

if (Number.isNaN(tournamentId) || tournamentId <= 0) {
  loadError.value = 'Identifiant de tournoi invalide.'
} else {
  try {
    const [tournamentResponse, bracketResponse] = await Promise.all([
      fetchTournament(tournamentId),
      fetchTournamentBracket(tournamentId),
    ])
    tournament.value = tournamentResponse
    bracket.value = bracketResponse
  } catch (error) {
    const status =
      typeof error === 'object' && error !== null && 'status' in error ? error.status : null
    if (status === 404) {
      loadError.value = 'Ce tournoi est introuvable.'
    } else if (status === 403) {
      loadError.value = "Vous n'avez pas accès à ce tournoi."
    } else {
      loadError.value =
        error instanceof Error ? error.message : 'Impossible de charger ce tournoi.'
    }
  }
}
const userMemberships = ref<UserMembership[]>([])
const isJoining = ref(false)
const isLeaving = ref(false)
const isStarting = ref(false)
const isStartDialogOpen = ref(false)
const isDeleteDialogOpen = ref(false)
const isUpdatingStatus = ref(false)
const isDeleting = ref(false)
const isScoreDialogOpen = ref(false)
const isForfeitDialogOpen = ref(false)
const selectedMatch = ref<TournamentBracketMatch | null>(null)
const scorePlayer1 = ref<number | ''>('')
const scorePlayer2 = ref<number | ''>('')
const disputeReason = ref('')
const forfeitUserId = ref<number | null>(null)
const isReportingScore = ref(false)
const isForfeiting = ref(false)
const registrationError = ref('')
const startError = ref('')
const scoreError = ref('')
const forfeitError = ref('')
const exportingFormat = ref<TournamentExportFormat | null>(null)
const isFinished = computed(() => tournament.value?.status === 'finished')
const isRegistered = computed(() =>
  Boolean(
    tournament.value?.participants.some((participant) => participant.user_id === user.value?.id),
  ),
)

const winnerName = computed(() => {
  if (!tournament.value?.winner_id) return null
  const p = tournament.value.participants.find(
    (participant) => participant.user_id === tournament.value?.winner_id,
  )
  return p ? p.user.full_name || p.user.username : null
})

const isOrganizer = computed(() => {
  if (!user.value || !tournament.value) return false
  if (user.value.is_superuser) return true
  const assocId = tournament.value.association_id ?? tournament.value.association?.id
  return userMemberships.value.some(
    (m) =>
      m.association_id === assocId &&
      ['admin', 'organizer'].includes(m.role?.name?.toLowerCase() ?? ''),
  )
})

const disputedMatches = computed(() =>
  bracket.value.filter((match) => match.status === 'disputed'),
)

let socket: WebSocket | null = null

onMounted(async () => {
  if (user.value) {
    try {
      userMemberships.value = await fetchMyMemberships()
    } catch {
      userMemberships.value = []
    }
  }

  if (!tournament.value) return

  socket = connectTournamentWebSocket(tournamentId, (data) => {
    if (data.bracket) {
      const previousDisputedIds = new Set(
        bracket.value.filter((m) => m.status === 'disputed').map((m) => m.id),
      )
      bracket.value = data.bracket
      if (isOrganizer.value) {
        const newlyDisputed = data.bracket.filter(
          (m) => m.status === 'disputed' && !previousDisputedIds.has(m.id),
        )
        for (const match of newlyDisputed) {
          toastWarning(
            `Litige déclaré : ${match.players[0].name} vs ${match.players[1].name}. Arbitrage requis.`,
          )
        }
      }
    }
    if (data.status && tournament.value) {
      tournament.value.status = data.status
    }
    if (typeof data.winner_id !== 'undefined' && tournament.value) {
      tournament.value.winner_id = data.winner_id
    }
  })
})

onUnmounted(() => {
  if (socket) {
    socket.close()
    socket = null
  }
})

async function handleJoin(): Promise<void> {
  isJoining.value = true
  registrationError.value = ''

  try {
    const participant: TournamentParticipant = await joinTournament(tournamentId)
    tournament.value?.participants.push(participant)
    toastSuccess('Inscription confirmée ! Vous participez à ce tournoi.')
  } catch (error) {
    const msg =
      typeof error === 'object' &&
      error !== null &&
      'data' in error &&
      typeof error.data === 'object' &&
      error.data !== null &&
      'detail' in error.data &&
      typeof error.data.detail === 'string'
        ? error.data.detail === 'Tournament is full'
          ? 'Ce tournoi est complet.'
          : error.data.detail
        : error instanceof Error
          ? error.message
          : 'Impossible de rejoindre ce tournoi.'
    registrationError.value = msg
    toastError(msg)
  } finally {
    isJoining.value = false
  }
}

async function handleLeave(): Promise<void> {
  isLeaving.value = true
  registrationError.value = ''

  try {
    await leaveTournament(tournamentId)
    if (tournament.value) {
      tournament.value.participants = tournament.value.participants.filter(
        (participant) => participant.user_id !== user.value?.id,
      )
    }
    toastSuccess('Vous avez quitté le tournoi avec succès.')
  } catch (error) {
    const msg = error instanceof Error ? error.message : 'Impossible de quitter ce tournoi.'
    registrationError.value = msg
    toastError(msg)
  } finally {
    isLeaving.value = false
  }
}

async function handleStart(): Promise<void> {
  isStarting.value = true
  startError.value = ''

  try {
    const response = await startTournament(tournamentId)
    if (tournament.value) {
      tournament.value.status = response.status
    }
    bracket.value = response.bracket
    isStartDialogOpen.value = false
    toastSuccess('Tournoi lancé avec succès ! L’arbre a été généré.')
  } catch (error) {
    if (
      typeof error === 'object' &&
      error !== null &&
      'data' in error &&
      typeof error.data === 'object' &&
      error.data !== null &&
      'detail' in error.data &&
      error.data.detail === 'Tournament must have at least 2 participants to be started'
    ) {
      startError.value = 'Le tournoi doit avoir au moins deux inscrits pour être lancé.'
    } else {
      startError.value =
        error instanceof Error ? error.message : 'Impossible de lancer ce tournoi.'
    }
    toastError(startError.value)
  } finally {
    isStarting.value = false
  }
}

function canInteractWithMatch(match: TournamentBracketMatch): boolean {
  if (!user.value || !tournament.value) return false
  if (tournament.value.status !== 'ongoing') return false
  if (
    match.winner_id !== null ||
    match.status === 'completed' ||
    match.status === 'winner' ||
    match.status === 'loser'
  ) {
    return false
  }

  const [p1, p2] = match.players
  if (!p1.id || !p2.id) return false
  if (
    p1.name === 'En attente' ||
    p2.name === 'En attente' ||
    p1.name === 'BYE' ||
    p2.name === 'BYE'
  ) {
    return false
  }

  if (isOrganizer.value) return true
  if (match.status === 'disputed') return false

  return user.value.id === p1.id || user.value.id === p2.id
}

function handleSelectMatch(match: TournamentBracketMatch): void {
  // Prevent any unauthorized interaction
  if (!canInteractWithMatch(match)) return

  selectedMatch.value = match
  scorePlayer1.value = match.players[0].score ?? 0
  scorePlayer2.value = match.players[1].score ?? 0
  disputeReason.value = ''
  scoreError.value = ''
  isScoreDialogOpen.value = true
}

async function handleReportScore(): Promise<void> {
  if (!selectedMatch.value) return
  if (!canInteractWithMatch(selectedMatch.value)) return
  if (scorePlayer1.value === '' || scorePlayer2.value === '') {
    scoreError.value = 'Veuillez saisir un score pour chaque joueur.'
    toastError(scoreError.value)
    return
  }

  isReportingScore.value = true
  scoreError.value = ''

  try {
    if (isOrganizer.value && selectedMatch.value.status === 'disputed') {
      await resolveDispute(
        tournamentId,
        selectedMatch.value.id,
        Number(scorePlayer1.value),
        Number(scorePlayer2.value),
        disputeReason.value,
      )
      toastSuccess('Litige arbitré et score validé !')
    } else {
      await reportScore(
        tournamentId,
        selectedMatch.value.id,
        Number(scorePlayer1.value),
        Number(scorePlayer2.value),
      )
      toastSuccess('Score bien enregistré')
    }
    isScoreDialogOpen.value = false
    bracket.value = await fetchTournamentBracket(tournamentId)
  } catch (error) {
    const msg =
      typeof error === 'object' &&
      error !== null &&
      'data' in error &&
      typeof error.data === 'object' &&
      error.data !== null &&
      'detail' in error.data &&
      typeof error.data.detail === 'string'
        ? error.data.detail
        : error instanceof Error
          ? error.message
          : 'Impossible d’enregistrer le score.'
    scoreError.value = msg
    toastError(msg)
  } finally {
    isReportingScore.value = false
  }
}

const canDeclareForfeit = computed(() => {
  if (!selectedMatch.value) return false
  return canInteractWithMatch(selectedMatch.value)
})

const hasInteractiveMatches = computed(() =>
  bracket.value.some((m) => canInteractWithMatch(m)),
)

function handleOpenForfeitDialog(): void {
  if (!selectedMatch.value) return
  const [p1, p2] = selectedMatch.value.players
  if (user.value?.id === p1.id) {
    forfeitUserId.value = p1.id
  } else if (user.value?.id === p2.id) {
    forfeitUserId.value = p2.id
  } else {
    forfeitUserId.value = p1.id
  }
  forfeitError.value = ''
  isForfeitDialogOpen.value = true
}

async function handleConfirmForfeit(): Promise<void> {
  if (!selectedMatch.value || !forfeitUserId.value) return
  isForfeiting.value = true
  forfeitError.value = ''

  try {
    const res = await declareForfeit(
      tournamentId,
      selectedMatch.value.id,
      forfeitUserId.value,
    )
    toastSuccess(res.message || 'Forfait enregistré. L’adversaire est qualifié pour le tour suivant.')
    isForfeitDialogOpen.value = false
    isScoreDialogOpen.value = false
    bracket.value = await fetchTournamentBracket(tournamentId)
  } catch (error) {
    const msg =
      typeof error === 'object' &&
      error !== null &&
      'data' in error &&
      typeof error.data === 'object' &&
      error.data !== null &&
      'detail' in error.data &&
      typeof error.data.detail === 'string'
        ? error.data.detail
        : error instanceof Error
          ? error.message
          : 'Impossible de déclarer le forfait.'
    forfeitError.value = msg
    toastError(msg)
  } finally {
    isForfeiting.value = false
  }
}

async function handleOpenRegistrations(): Promise<void> {
  isUpdatingStatus.value = true
  try {
    const updated = await updateTournament(tournamentId, { status: 'open' })
    if (tournament.value) {
      tournament.value.status = updated.status
    }
    toastSuccess('Inscriptions ouvertes pour ce tournoi !')
  } catch (error) {
    toastError(
      error instanceof Error ? error.message : "Impossible d'ouvrir les inscriptions.",
    )
  } finally {
    isUpdatingStatus.value = false
  }
}

async function handleDeleteTournament(): Promise<void> {
  isDeleting.value = true
  try {
    await deleteTournament(tournamentId)
    toastSuccess('Tournoi supprimé avec succès.')
    isDeleteDialogOpen.value = false
    await router.push('/')
  } catch (error) {
    toastError(
      error instanceof Error ? error.message : 'Impossible de supprimer ce tournoi.',
    )
  } finally {
    isDeleting.value = false
  }
}

/** Read the API error detail; with a blob response it arrives as a Blob, not as JSON. */
async function readExportError(error: unknown): Promise<string> {
  const data =
    typeof error === 'object' && error !== null && 'data' in error ? error.data : undefined
  try {
    const parsed: unknown = data instanceof Blob ? JSON.parse(await data.text()) : data
    if (
      typeof parsed === 'object' &&
      parsed !== null &&
      'detail' in parsed &&
      typeof parsed.detail === 'string'
    ) {
      return parsed.detail
    }
  } catch {
    // Not a JSON error body: fall back to the generic message below.
  }
  return error instanceof Error ? error.message : "Impossible d'exporter les résultats."
}

async function handleExport(format: TournamentExportFormat): Promise<void> {
  if (!isFinished.value || exportingFormat.value) return
  exportingFormat.value = format
  try {
    if (!tournament.value) return
    const file = await exportTournament(tournamentId, format)
    downloadBlob(file, buildExportFilename(tournament.value, format))
    toastSuccess(`Résultats exportés en ${format.toUpperCase()}.`)
  } catch (error) {
    toastError(await readExportError(error))
  } finally {
    exportingFormat.value = null
  }
}

const statusContent: Record<TournamentStatus, { label: string; color: string }> = {
  draft: { label: 'Bientôt disponible', color: 'bg-amber-100 text-amber-800' },
  open: { label: 'Inscriptions ouvertes', color: 'bg-emerald-100 text-emerald-800' },
  ongoing: { label: 'Tournoi en cours', color: 'bg-sky-100 text-sky-800' },
  finished: { label: 'Tournoi terminé', color: 'bg-violet-100 text-violet-800' },
}

function formatDate(date: string | null): string | null {
  if (!date) return null

  return new Intl.DateTimeFormat('fr-FR', { dateStyle: 'medium' }).format(new Date(date))
}
</script>

<template>
  <main class="min-h-screen bg-transparent px-4 py-10 sm:px-6 lg:px-8">
    <div class="mx-auto max-w-6xl">
      <RouterLink to="/" class="text-sm font-semibold text-primary hover:underline">
        Retour aux tournois
      </RouterLink>

      <div
        v-if="loadError || !tournament"
        role="alert"
        class="mt-6 rounded-2xl border border-red-200 bg-red-50 p-8 text-center dark:border-red-900/50 dark:bg-red-950/30"
      >
        <p class="text-base font-bold text-danger">
          {{ loadError || 'Tournoi introuvable.' }}
        </p>
        <RouterLink
          to="/"
          class="mt-4 inline-flex items-center rounded-lg bg-primary px-4 py-2 text-sm font-bold text-white shadow-sm transition-colors hover:bg-primary-hover"
        >
          Retour à l'accueil
        </RouterLink>
      </div>

      <template v-else>
      <header class="mt-6 rounded-3xl bg-linear-to-r from-blue-600 to-violet-600 p-8 text-white shadow-lg">
        <div class="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p class="text-sm font-semibold uppercase tracking-wide text-blue-100">
              {{ tournament.association.name }}
            </p>
            <h1 class="mt-2 text-3xl font-black sm:text-4xl">{{ tournament.name }}</h1>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <span
              v-if="tournament.format === 'double_elimination'"
              class="rounded-full border border-white/30 bg-white/15 px-3.5 py-2 text-xs font-bold text-white backdrop-blur-xs"
            >
              🔄 Double élimination
            </span>
            <span :class="['rounded-full px-4 py-2 text-sm font-bold', statusContent[tournament.status].color]">
              {{ statusContent[tournament.status].label }}
            </span>
          </div>
        </div>
        <p v-if="tournament.description" class="mt-5 max-w-2xl text-blue-50">
          {{ tournament.description }}
        </p>
        <div
          v-if="tournament.status === 'finished' && winnerName"
          class="mt-6 inline-flex items-center gap-3 rounded-2xl border border-amber-300/60 bg-amber-400/20 px-5 py-3 text-amber-50 backdrop-blur-sm"
        >
          <span class="text-2xl" aria-hidden="true">🏆</span>
          <div>
            <p class="text-xs font-semibold uppercase tracking-wider text-amber-200">
              Vainqueur du tournoi
            </p>
            <p class="text-lg font-black text-white">{{ winnerName }}</p>
          </div>
        </div>
        <div v-if="user && tournament.status === 'open'" class="mt-6">
          <div v-if="!isRegistered" class="flex flex-wrap gap-3">
            <UIButton variant="secondary" :loading="isJoining" @click="handleJoin">
              Rejoindre le tournoi
            </UIButton>
          </div>
          <div v-else class="flex flex-wrap items-center gap-3">
            <p class="text-sm font-semibold text-blue-100">Vous participez à ce tournoi.</p>
            <UIButton variant="danger" :loading="isLeaving" @click="handleLeave">
              Quitter le tournoi
            </UIButton>
          </div>
          <p v-if="registrationError" role="alert" class="mt-3 text-sm font-semibold text-red-100">
            {{ registrationError }}
          </p>
        </div>
        <div v-if="isOrganizer" class="mt-6 flex flex-wrap gap-3">
          <UIButton
            v-if="tournament.status === 'draft'"
            variant="secondary"
            :loading="isUpdatingStatus"
            @click="handleOpenRegistrations"
          >
            Ouvrir les inscriptions
          </UIButton>
          <UIButton
            v-if="['draft', 'open'].includes(tournament.status)"
            variant="primary"
            @click="isStartDialogOpen = true"
          >
            Lancer le tournoi
          </UIButton>
          <UIButton variant="danger" @click="isDeleteDialogOpen = true">
            Supprimer le tournoi
          </UIButton>
        </div>
        <div v-if="isOrganizer" class="mt-6">
          <div class="flex flex-wrap gap-3" role="group" aria-label="Exporter les résultats">
            <UIButton
              variant="secondary"
              :disabled="!isFinished || exportingFormat !== null"
              :loading="exportingFormat === 'json'"
              @click="handleExport('json')"
            >
              Exporter en JSON
            </UIButton>
            <UIButton
              variant="secondary"
              :disabled="!isFinished || exportingFormat !== null"
              :loading="exportingFormat === 'csv'"
              @click="handleExport('csv')"
            >
              Exporter en CSV
            </UIButton>
          </div>
          <p v-if="!isFinished" class="mt-2 text-sm text-blue-100">
            L'export des résultats sera disponible une fois le tournoi terminé.
          </p>
        </div>
      </header>

      <UIDialog
        v-model="isDeleteDialogOpen"
        title="Supprimer le tournoi"
        description="Cette action est irréversible et supprimera toutes les données associées."
      >
        <p>Voulez-vous vraiment supprimer « {{ tournament.name }} » ?</p>
        <template #footer="{ close }">
          <UIButton variant="ghost" :disabled="isDeleting" @click="close">
            Annuler
          </UIButton>
          <UIButton variant="danger" :loading="isDeleting" @click="handleDeleteTournament">
            Confirmer la suppression
          </UIButton>
        </template>
      </UIDialog>

      <UIDialog
        v-model="isStartDialogOpen"
        title="Lancer le tournoi"
        description="Cette action va démarrer le tournoi et générer son bracket."
      >
        <p>Voulez-vous vraiment lancer « {{ tournament.name }} » ?</p>
        <p v-if="startError" role="alert" class="mt-4 text-sm font-semibold text-danger">
          {{ startError }}
        </p>
        <template #footer="{ close }">
          <UIButton variant="ghost" :disabled="isStarting" @click="close">
            Annuler
          </UIButton>
          <UIButton variant="primary" :loading="isStarting" @click="handleStart">
            Confirmer le lancement
          </UIButton>
        </template>
      </UIDialog>

      <UIDialog
        v-model="isScoreDialogOpen"
        title="Saisir le score du match"
        description="Renseignez le score final des deux adversaires."
      >
        <div v-if="selectedMatch" class="space-y-4">
          <div
            v-if="selectedMatch.status === 'disputed'"
            class="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-700/60 dark:bg-amber-950/40 dark:text-amber-200"
          >
            <p class="font-bold">⚠️ Match en litige</p>
            <p v-if="selectedMatch.player1_reported_score" class="mt-1">
              {{ selectedMatch.players[0].name }} a déclaré :
              <strong>{{ selectedMatch.player1_reported_score[0] }} - {{ selectedMatch.player1_reported_score[1] }}</strong>
            </p>
            <p v-if="selectedMatch.player2_reported_score">
              {{ selectedMatch.players[1].name }} a déclaré :
              <strong>{{ selectedMatch.player2_reported_score[0] }} - {{ selectedMatch.player2_reported_score[1] }}</strong>
            </p>
          </div>
          <div class="flex items-center justify-between gap-4 rounded-xl border border-dialog-border bg-secondary/10 p-3">
            <span class="font-bold text-gray-900 dark:text-gray-100">{{ selectedMatch.players[0].name }}</span>
            <input
              v-model.number="scorePlayer1"
              type="number"
              min="0"
              class="w-20 rounded-lg border border-dialog-border bg-dialog-bg p-2 text-center text-lg font-bold"
              placeholder="0"
            />
          </div>
          <div class="flex items-center justify-between gap-4 rounded-xl border border-dialog-border bg-secondary/10 p-3">
            <span class="font-bold text-gray-900 dark:text-gray-100">{{ selectedMatch.players[1].name }}</span>
            <input
              v-model.number="scorePlayer2"
              type="number"
              min="0"
              class="w-20 rounded-lg border border-dialog-border bg-dialog-bg p-2 text-center text-lg font-bold"
              placeholder="0"
            />
          </div>
          <div v-if="isOrganizer && selectedMatch.status === 'disputed'">
            <label for="dispute-reason" class="block text-xs font-semibold text-slate-700">
              Motif de l'arbitrage (optionnel)
            </label>
            <input
              id="dispute-reason"
              v-model="disputeReason"
              type="text"
              class="mt-1 w-full rounded-lg border border-dialog-border bg-dialog-bg p-2 text-sm"
              placeholder="Ex: Score vérifié par l'arbitre"
            />
          </div>
          <p v-if="scoreError" role="alert" class="text-sm font-semibold text-danger">
            {{ scoreError }}
          </p>
        </div>
        <template #footer="{ close }">
          <div class="flex w-full items-center justify-between gap-3">
            <UIButton
              v-if="canDeclareForfeit"
              variant="danger"
              type="button"
              :disabled="isReportingScore || isForfeiting"
              @click="handleOpenForfeitDialog"
            >
              Déclarer forfait
            </UIButton>
            <div class="ms-auto flex items-center gap-2">
              <UIButton variant="ghost" :disabled="isReportingScore" @click="close">
                Annuler
              </UIButton>
              <UIButton variant="primary" :loading="isReportingScore" @click="handleReportScore">
                Enregistrer le score
              </UIButton>
            </div>
          </div>
        </template>
      </UIDialog>

      <UIDialog
        v-model="isForfeitDialogOpen"
        title="Déclarer forfait"
        description="Cette action est irréversible. L'adversaire sera automatiquement déclaré vainqueur (3-0) et qualifié pour le tour suivant."
      >
        <div v-if="selectedMatch" class="space-y-4">
          <div v-if="isOrganizer" class="space-y-3">
            <label class="block text-sm font-semibold text-slate-800 dark:text-gray-200">
              Sélectionnez le participant déclarant forfait (ou absent) :
            </label>
            <div class="space-y-2">
              <label
                v-for="player in selectedMatch.players"
                :key="player.id ?? player.name"
                class="flex cursor-pointer items-center gap-3 rounded-lg border border-dialog-border bg-secondary/10 p-3 hover:bg-secondary/20"
              >
                <input
                  v-model="forfeitUserId"
                  type="radio"
                  name="forfeit-player-choice"
                  :value="player.id"
                  class="text-primary focus:ring-primary"
                />
                <span class="font-bold text-gray-900 dark:text-gray-100">{{ player.name }}</span>
              </label>
            </div>
          </div>
          <p v-else class="text-sm text-slate-700 dark:text-gray-300">
            Voulez-vous vraiment déclarer forfait pour ce match ? Votre adversaire remportera la victoire technique (3-0) et sera propulsé au tour suivant.
          </p>
          <p v-if="forfeitError" role="alert" class="text-sm font-semibold text-danger">
            {{ forfeitError }}
          </p>
        </div>
        <template #footer="{ close }">
          <UIButton variant="ghost" :disabled="isForfeiting" @click="close">
            Annuler
          </UIButton>
          <UIButton variant="danger" :loading="isForfeiting" @click="handleConfirmForfeit">
            Confirmer le forfait
          </UIButton>
        </template>
      </UIDialog>

      <div
        v-if="isOrganizer && disputedMatches.length > 0"
        role="alert"
        class="mt-6 rounded-2xl border border-amber-300 bg-amber-50 p-5 text-amber-950 shadow-sm dark:border-amber-700/60 dark:bg-amber-950/40 dark:text-amber-100"
      >
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p class="text-base font-black">
              ⚠️ {{ disputedMatches.length === 1 ? '1 match en litige nécessite votre arbitrage' : `${disputedMatches.length} matchs en litige nécessitent votre arbitrage` }}
            </p>
            <p class="mt-1 text-sm text-amber-900/90 dark:text-amber-200/90">
              Deux adversaires ont saisi des scores différents. Sélectionnez un match pour trancher manuellement le résultat.
            </p>
          </div>
        </div>
        <div class="mt-4 flex flex-wrap gap-2">
          <UIButton
            v-for="match in disputedMatches"
            :key="match.id"
            variant="secondary"
            type="button"
            @click="handleSelectMatch(match)"
          >
            Arbitrer : {{ match.players[0].name }} vs {{ match.players[1].name }}
          </UIButton>
        </div>
      </div>

      <div class="mt-8 grid gap-8 lg:grid-cols-[minmax(0,1fr)_18rem]">
        <section class="rounded-2xl border border-dialog-border bg-dialog-bg p-6 shadow-sm" aria-labelledby="bracket-title">
          <h2 id="bracket-title" class="mb-5 text-2xl font-black text-slate-900">Bracket</h2>
          <TournamentBracket
            :matches="bracket"
            :format="tournament.format"
            :is-match-interactive="canInteractWithMatch"
            @select-match="handleSelectMatch"
          />
          <p v-if="hasInteractiveMatches" class="mt-3 text-xs font-semibold text-primary">
            Cliquez sur votre match en cours pour saisir les scores ou déclarer forfait.
          </p>
        </section>

        <aside class="space-y-6">
          <section class="rounded-2xl border border-dialog-border bg-dialog-bg p-6 shadow-sm">
            <h2 class="text-lg font-black text-slate-900">Informations</h2>
            <dl class="mt-4 space-y-3 text-sm text-slate-600">
              <div v-if="formatDate(tournament.start_date)">
                <dt class="font-bold">Début</dt>
                <dd>{{ formatDate(tournament.start_date) }}</dd>
              </div>
              <div v-if="formatDate(tournament.end_date)">
                <dt class="font-bold">Fin</dt>
                <dd>{{ formatDate(tournament.end_date) }}</dd>
              </div>
              <div>
                <dt class="font-bold">Participants</dt>
                <dd>{{ tournament.total_participants ?? tournament.participants.length }}</dd>
              </div>
            </dl>
          </section>

          <section class="rounded-2xl border border-dialog-border bg-dialog-bg p-6 shadow-sm">
            <h2 class="text-lg font-black text-slate-900">Participants</h2>
            <ul class="mt-4 space-y-2 text-sm text-slate-600">
              <li v-for="participant in tournament.participants" :key="participant.user_id">
                {{ participant.user.full_name || participant.user.username }}
              </li>
              <li v-if="!tournament.participants.length" class="text-dialog-muted">
                Aucun participant pour le moment.
              </li>
            </ul>
          </section>
        </aside>
      </div>
      </template>
    </div>
  </main>
</template>
