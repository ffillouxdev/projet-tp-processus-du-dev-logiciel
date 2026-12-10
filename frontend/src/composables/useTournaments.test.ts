import { describe, expect, it } from 'vitest'
import { buildTournamentQuery } from './useTournaments'

describe('buildTournamentQuery', () => {
  it('returns an empty query without criteria', () => {
    expect(buildTournamentQuery()).toEqual({})
    expect(buildTournamentQuery({ search: '   ', status: null })).toEqual({})
  })

  it('trims the search term', () => {
    expect(buildTournamentQuery({ search: '  rocket ' })).toEqual({ search: 'rocket' })
  })

  it('combines the search term and the status filter', () => {
    expect(buildTournamentQuery({ search: 'échecs', status: 'ongoing' })).toEqual({
      search: 'échecs',
      status: 'ongoing',
    })
  })

  it('keeps the status filter alone', () => {
    expect(buildTournamentQuery({ status: 'finished' })).toEqual({ status: 'finished' })
  })
})
