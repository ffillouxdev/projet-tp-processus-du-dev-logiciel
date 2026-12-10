import { describe, expect, it } from 'vitest'
import { buildExportFilename, buildTournamentQuery } from './useTournaments'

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

describe('buildExportFilename', () => {
  it('builds an ASCII slug from the tournament name', () => {
    expect(buildExportFilename({ id: 12, name: "Blitz d'automne" }, 'csv')).toBe(
      'tournoi-12-blitz-d-automne.csv',
    )
  })

  it('drops accents', () => {
    expect(buildExportFilename({ id: 3, name: 'Coupe Été à Évry' }, 'json')).toBe(
      'tournoi-3-coupe-ete-a-evry.json',
    )
  })

  it('falls back to the id when the name has no ASCII letter', () => {
    expect(buildExportFilename({ id: 7, name: '🏆🏆' }, 'json')).toBe('tournoi-7.json')
  })
})
