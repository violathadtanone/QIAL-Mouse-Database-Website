import { fileURLToPath } from 'node:url'
import { loadEnv } from 'vite'
import type { APIRequestContext } from '@playwright/test'
import { publicConfiguration } from '../../src/data/supabaseClient'

export function publicResearchConfiguration() {
  const root = fileURLToPath(new URL('../../../', import.meta.url))
  const env = loadEnv('development', root, 'VITE_')
  return publicConfiguration(
    env.VITE_SUPABASE_URL,
    env.VITE_SUPABASE_PUBLISHABLE_KEY,
  )
}
export async function liveReferenceSnapshot(request: APIRequestContext) {
  const config = publicResearchConfiguration()
  async function fetchRows(table: string, parameters: string) {
    try {
      const response = await request.get(
        `${config.url}/rest/v1/${table}?${parameters}`,
        { headers: { apikey: config.key, Prefer: 'count=exact' } },
      )
      if (!response.ok()) throw new Error()
      return {
        rows: (await response.json()) as { animal_id: string | null }[],
        count: Number(response.headers()['content-range']?.split('/')[1]),
      }
    } catch {
      throw new Error(
        'Could not retrieve the independent public research reference snapshot',
      )
    }
  }
  async function identifiers(table: string, order: string) {
    const rows: { animal_id: string | null }[] = []
    for (let offset = 0; offset < 50_000; offset += 500) {
      const batch = await fetchRows(
        table,
        `select=animal_id&order=${order}&offset=${offset}&limit=500`,
      )
      rows.push(...batch.rows)
      if (batch.rows.length < 500) return rows
    }
    throw new Error('Reference pagination budget exceeded')
  }
  const animals = await identifiers('Animal', 'animal_id')
  const images = await identifiers('Image', 'image_id')
  const animalIds = new Set(animals.map((a) => a.animal_id))
  const studies = await fetchRows('Studies', 'select=study_id&limit=1')
  return [
    animalIds.size,
    images.length,
    new Set(
      images.filter((i) => animalIds.has(i.animal_id)).map((i) => i.animal_id),
    ).size,
    studies.count,
  ]
}
