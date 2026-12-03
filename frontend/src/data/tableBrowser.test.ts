import { describe, expect, it } from 'vitest'
import { getPublicTableConfig, publicTableConfigs } from './tableBrowser'

describe('public table browser allowlist', () => {
  it('exposes only reviewed columns for the Animal table', () => {
    expect(getPublicTableConfig('Animal')).toMatchObject({
      available: true,
      columns: ['animal_id', 'genotype', 'sex', 'diet', 'lifestyle'],
    })
  })

  it('keeps unreviewed tables visible but unavailable', () => {
    const pending = publicTableConfigs.find((entry) => entry.table === 'Metadata Chunks')
    expect(pending).toMatchObject({ available: false, columns: [] })
  })
})
