import { $fetch } from 'ofetch'
import { useAuth } from './useAuth'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

export type TournamentStatus = 'draft' | 'open' | 'ongoing' | 'finished'
export type TournamentFormat = 'single_elimination' | 'double_elimination'
export type BracketType = 'winners' | 'losers' | 'grand_final'

export interface TournamentFilters {
  search?: string
  status?: TournamentStatus | null
}

/** Build the query string of GET /tournaments, leaving out empty criteria. */
export function buildTournamentQuery(filters: TournamentFilters = {}): Record<string, string> {
  const query: Record<string, string> = {}
  const search = filters.search?.trim()
  if (search) query.search = search
  if (filters.status) query.status = filters.status
  return query
}

const publicApi = $fetch.create({ baseURL: API_BASE_URL })

export type TournamentExportFormat = 'json' | 'csv'

/** ASCII file name matching the API one, e.g. `tournoi-12-blitz-d-automne.csv`. */
export function buildExportFilename(
  tournament: Pick<Tournament, 'id' | 'name'>,
  format: TournamentExportFormat,
): string {
  const slug = tournament.name
    .normalize('NFKD')
    // Drop accents and any other non-printable-ASCII character, like the API does.
    .replace(/[^ -~]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
  const stem = slug ? `tournoi-${tournament.id}-${slug}` : `tournoi-${tournament.id}`
  return `${stem}.${format}`
}

/** Trigger the browser download of a file built in memory. */
export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

export interface Tournament {
  id: number
  name: string
  description: string | null
  game: string | null
  format?: TournamentFormat
  status: TournamentStatus
  max_participants: number | null
  start_date: string | null
  end_date: string | null
  association_id: number
  winner_id?: number | null
  created_at: string
  updated_at: string
}

export interface TournamentParticipant {
  tournament_id: number
  user_id: number
  registered_at: string
  user: {
    id: number
    username: string
    full_name: string | null
  }
}

export interface TournamentBracketPlayer {
  id: number | null
  name: string
  score: number | null
  status: 'winner' | 'loser' | 'pending'
}

export interface TournamentDispute {
  match_id: number
  tournament_id: number
  round_name: string
  round_number: number
  match_order: number
  player1: TournamentBracketPlayer
  player2: TournamentBracketPlayer
  player1_reported_score: [number, number] | null
  player2_reported_score: [number, number] | null
  status: string
}

export interface TournamentBracketMatch {
  id: number
  round: string
  round_number: number
  match_order: number
  bracket_type?: BracketType
  players: [TournamentBracketPlayer, TournamentBracketPlayer]
  winner_id: number | null
  status: 'pending' | 'awaiting_confirmation' | 'disputed' | 'completed' | 'winner' | 'loser' | string
  next_match_id: number | null
  loser_next_match_id?: number | null
  player1_reported_score?: [number, number] | null
  player2_reported_score?: [number, number] | null
}

export interface TournamentStartResponse {
  message: string
  tournament_id: number
  status: TournamentStatus
  total_participants: number
  total_matches: number
  bracket: TournamentBracketMatch[]
}

export interface TournamentWebSocketMessage {
  type: 'initial_bracket' | 'bracket_updated' | string
  tournament_id: number
  status: TournamentStatus
  winner_id: number | null
  bracket: TournamentBracketMatch[]
}

export interface TournamentDetail extends Tournament {
  association: {
    id: number
    name: string
    description: string | null
  }
  participants: TournamentParticipant[]
  bracket?: TournamentBracketMatch[]
  total_participants?: number
  total_matches?: number
  message?: string
}

export interface AssociationSummary {
  id: number
  name: string
  description: string | null
}

export interface TournamentCreateInput {
  name: string
  description?: string | null
  game?: string | null
  format?: TournamentFormat
  status?: TournamentStatus
  max_participants?: number | null
  start_date?: string | null
  end_date?: string | null
  association_id: number
}

export function getTournamentWebSocketUrl(id: number): string {
  const wsBaseUrl = API_BASE_URL.replace(/^http:/, 'ws:').replace(/^https:/, 'wss:')
  return `${wsBaseUrl}/tournaments/${id}/ws`
}

export function connectTournamentWebSocket(
  id: number,
  onMessage: (data: TournamentWebSocketMessage) => void,
): WebSocket {
  const url = getTournamentWebSocketUrl(id)
  const socket = new WebSocket(url)

  socket.onmessage = (event: MessageEvent<string>) => {
    try {
      const data = JSON.parse(event.data) as TournamentWebSocketMessage
      onMessage(data)
    } catch {
      // Ignore unparseable frames
    }
  }

  return socket
}

export function useTournaments() {
  const { fetchWithAuth, isAuthenticated } = useAuth()

  async function fetchVisibleTournaments(filters: TournamentFilters = {}): Promise<Tournament[]> {
    const query = buildTournamentQuery(filters)
    // Visitors can browse published tournaments: the API filters drafts by access rights.
    if (!isAuthenticated.value) {
      return publicApi<Tournament[]>('/tournaments', { query })
    }
    return fetchWithAuth<Tournament[]>('/tournaments', { query })
  }

  async function fetchTournament(id: number): Promise<TournamentDetail> {
    if (isAuthenticated.value) {
      return fetchWithAuth<TournamentDetail>(`/tournaments/${id}`)
    }
    return $fetch<TournamentDetail>(`/tournaments/${id}`, { baseURL: API_BASE_URL })
  }

  async function fetchTournamentBracket(id: number): Promise<TournamentBracketMatch[]> {
    if (isAuthenticated.value) {
      return fetchWithAuth<TournamentBracketMatch[]>(`/tournaments/${id}/bracket`)
    }
    return $fetch<TournamentBracketMatch[]>(`/tournaments/${id}/bracket`, {
      baseURL: API_BASE_URL,
    })
  }

  async function joinTournament(id: number): Promise<TournamentParticipant> {
    return fetchWithAuth<TournamentParticipant>(`/tournaments/${id}/participants`, {
      method: 'POST',
    })
  }

  async function leaveTournament(id: number): Promise<void> {
    await fetchWithAuth(`/tournaments/${id}/participants/me`, {
      method: 'DELETE',
    })
  }

  async function startTournament(id: number): Promise<TournamentStartResponse> {
    return fetchWithAuth<TournamentStartResponse>(`/tournaments/${id}/start`, {
      method: 'POST',
    })
  }

  async function reportScore(
    tournamentId: number,
    matchId: number,
    scorePlayer1: number,
    scorePlayer2: number,
  ): Promise<{ message: string }> {
    return fetchWithAuth<{ message: string }>(
      `/tournaments/${tournamentId}/matches/${matchId}/score`,
      {
        method: 'PATCH',
        body: {
          score_player1: scorePlayer1,
          score_player2: scorePlayer2,
        },
      },
    )
  }

  async function declareForfeit(
    tournamentId: number,
    matchId: number,
    forfeitingUserId?: number,
  ): Promise<{ message: string }> {
    return fetchWithAuth<{ message: string }>(
      `/tournaments/${tournamentId}/matches/${matchId}/forfeit`,
      {
        method: 'POST',
        body: forfeitingUserId ? { forfeiting_user_id: forfeitingUserId } : {},
      },
    )
  }

  async function fetchAssociations(): Promise<AssociationSummary[]> {
    return fetchWithAuth<AssociationSummary[]>('/associations')
  }

  async function exportTournament(id: number, format: TournamentExportFormat): Promise<Blob> {
    return fetchWithAuth<Blob, 'blob'>(`/tournaments/${id}/export`, {
      query: { format },
      responseType: 'blob',
    })
  }

  async function createTournament(input: TournamentCreateInput): Promise<Tournament> {
    return fetchWithAuth<Tournament>('/tournaments', {
      method: 'POST',
      body: input,
    })
  }

  async function updateTournament(
    id: number,
    input: Partial<Omit<TournamentCreateInput, 'association_id'>>,
  ): Promise<Tournament> {
    return fetchWithAuth<Tournament>(`/tournaments/${id}`, {
      method: 'PATCH',
      body: input,
    })
  }

  async function deleteTournament(id: number): Promise<void> {
    await fetchWithAuth(`/tournaments/${id}`, {
      method: 'DELETE',
    })
  }

  async function fetchTournamentDisputes(tournamentId: number): Promise<TournamentDispute[]> {
    return fetchWithAuth<TournamentDispute[]>(`/tournaments/${tournamentId}/disputes`)
  }

  async function resolveDispute(
    tournamentId: number,
    matchId: number,
    scorePlayer1: number,
    scorePlayer2: number,
    reason?: string,
  ): Promise<{ message: string }> {
    return fetchWithAuth<{ message: string }>(
      `/tournaments/${tournamentId}/matches/${matchId}/resolve-dispute`,
      {
        method: 'POST',
        body: {
          score_player1: scorePlayer1,
          score_player2: scorePlayer2,
          reason: reason?.trim() || null,
        },
      },
    )
  }

  return {
    fetchVisibleTournaments,
    fetchTournament,
    fetchTournamentBracket,
    fetchAssociations,
    createTournament,
    updateTournament,
    deleteTournament,
    exportTournament,
    joinTournament,
    leaveTournament,
    startTournament,
    reportScore,
    fetchTournamentDisputes,
    resolveDispute,
    declareForfeit,
    connectTournamentWebSocket,
  }
}
