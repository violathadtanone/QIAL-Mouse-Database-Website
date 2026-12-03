import { describe, expect, it } from 'vitest'
import { getPublicTableConfig } from './tableBrowser'

describe('public table browser allowlist', () => {
  it('exposes only reviewed columns for the Animal table', () => {
    expect(getPublicTableConfig('Animal')).toMatchObject({
      available: true,
      columns: ['animal_id', 'genotype', 'sex', 'diet', 'lifestyle'],
    })
  })

  it('exposes reviewed genetic and anatomical fields with safe descriptions', () => {
    expect(getPublicTableConfig('DEG')).toMatchObject({
      available: true,
      columns: ['gene', 'comparison', 'baseMean', 'log2FoldChange', 'lfcSE', 'pvalue', 'padj', 'negLog10p'],
      order: ['gene', 'comparison'],
    })
    expect(getPublicTableConfig('Metadata Chunks')).toMatchObject({
      available: true,
      columns: ['prefix', 'metadata_id', 'mean', 'std', 'min', 'max', 'cov', 'nulls'],
    })
    expect(getPublicTableConfig('DEG').description).toContain(
      'not individual-animal gene-expression',
    )
  })

  it('keeps confirmed-empty tables visible but unavailable', () => {
    for (const table of ['FC Batch', 'RNAseq']) {
      expect(getPublicTableConfig(table)).toMatchObject({
        available: false,
        columns: [],
        description: expect.stringContaining('No rows are present'),
      })
    }
  })
})
