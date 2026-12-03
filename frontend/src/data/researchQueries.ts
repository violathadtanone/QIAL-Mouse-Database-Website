import { useQuery } from '@tanstack/react-query'
import { getFeaturedScan, getOverview } from './researchOverview'
import { getShowcaseImages } from './imagingShowcase'

export const researchQueryDefaults = {
  staleTime: 5 * 60_000,
  gcTime: 15 * 60_000,
  retry: 1,
  refetchOnWindowFocus: false,
}
export function useOverview() {
  return useQuery({ queryKey: ['research-overview'], queryFn: getOverview })
}
export function useFeaturedScan(enabled = true) {
  return useQuery({
    queryKey: ['featured-scan'],
    queryFn: getFeaturedScan,
    enabled,
  })
}
export function useShowcaseImages(enabled = true) {
  return useQuery({
    queryKey: ['showcase-images'],
    queryFn: getShowcaseImages,
    enabled,
  })
}
