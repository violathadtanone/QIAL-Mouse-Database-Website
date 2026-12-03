import { describe, expect, it } from 'vitest'
import { collectPages, summarizeStudies } from './researchOverview'
import { publicConfiguration } from './supabaseClient'

describe('complete and accurate research summaries', () => {
  it('retrieves a collection beyond a page boundary', async () => {
    const source = Array.from({ length: 1307 }, (_, i) => ({
      animal_id: `test-${i}`,
    }))
    const rows = await collectPages(async (from, to) =>
      source.slice(from, to + 1),
    )
    expect(rows).toHaveLength(1307)
    expect(rows.at(-1)?.animal_id).toBe('test-1306')
  })
  it('does not return a misleading partial collection when a page fails', async () => {
    await expect(
      collectPages(async (from) => {
        if (from > 0) throw new Error('Connection interrupted')
        return [1, 2]
      }, 2),
    ).rejects.toThrow('Connection interrupted')
  })
  it('excludes orphan memberships, deduplicates within a study, and preserves overlap', () => {
    const studies = [
      { study_id: 'a', study_name: 'Collection A' },
      { study_id: 'b', study_name: 'Collection B' },
      { study_id: 'c', study_name: 'Empty collection' },
    ]
    const memberships = [
      { animal_id: 'mouse-1', study_id: 'a' },
      { animal_id: 'mouse-1', study_id: 'a' },
      { animal_id: 'mouse-1', study_id: 'b' },
      { animal_id: 'absent', study_id: 'c' },
    ]
    expect(
      summarizeStudies(studies, memberships, new Set(['mouse-1'])).map(
        (s) => s.animalCount,
      ),
    ).toEqual([1, 1, 0])
  })
})
describe('browser configuration boundaries', () => {
  it('requires configuration without revealing supplied secrets in errors', () => {
    expect(() => publicConfiguration(undefined, undefined)).toThrow(
      'root .env.local',
    )
    expect(() =>
      publicConfiguration(
        'https://example.supabase.co',
        'sb_secret_do_not_display',
      ),
    ).toThrow('browser-safe')
    try {
      publicConfiguration(
        'https://example.supabase.co',
        'sb_secret_do_not_display',
      )
    } catch (error) {
      expect(String(error)).not.toContain('sb_secret_do_not_display')
    }
  })
})
