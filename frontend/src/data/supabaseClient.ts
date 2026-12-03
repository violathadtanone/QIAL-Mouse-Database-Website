import type { SupabaseClient } from '@supabase/supabase-js'

export function publicConfiguration(url: unknown, key: unknown) {
  if (typeof url !== 'string' || typeof key !== 'string' || !url || !key) {
    throw new Error(
      'Research data is not connected. Configure VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY in the root .env.local file, then restart the development server.',
    )
  }
  const parsed = new URL(url)
  if (parsed.protocol !== 'https:')
    throw new Error('The research data connection requires an HTTPS URL.')
  if (!key.startsWith('sb_publishable_'))
    throw new Error(
      'Use a browser-safe Supabase publishable key. Private or unrecognized keys are not supported.',
    )
  return { url, key }
}

let client: SupabaseClient | undefined
// Deliberately expose no write or RPC wrapper to the application.
export async function researchClient(): Promise<SupabaseClient> {
  if (!client) {
    const config = publicConfiguration(
      import.meta.env.VITE_SUPABASE_URL,
      import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY,
    )
    const { createClient } = await import('@supabase/supabase-js')
    client ??= createClient(config.url, config.key, {
      auth: {
        persistSession: false,
        autoRefreshToken: false,
        detectSessionInUrl: false,
      },
    })
  }
  return client
}
