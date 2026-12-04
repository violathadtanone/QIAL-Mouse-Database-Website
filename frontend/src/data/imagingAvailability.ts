import { useQuery } from '@tanstack/react-query'
import type { ImageRecord } from '../types/research'

const prefix = 'completedfiles/azurefiles/'
const bucket = 'qial-mri-data'
export class MissingCloudObject extends Error {}
export class UnusableCloudVolume extends Error {}
export interface VolumeInfo { type: 'image' | 'segmentation'; data_type: string; num_channels: number; scales: { size: number[]; resolution: number[]; voxel_offset?: number[] }[]; segment_properties?: string }
export interface Normalization { min: number; max: number; lower: number; upper: number; colorSpace?: string }
export interface ViewerMetadata { info: VolumeInfo; normalization?: Normalization; warnings: string[] }
export interface OriginalFileMetadata { name: string; size: string; contentType?: string; md5Hash?: string }
export function safeName(name: string) {
  if (!name || name.includes('/') || name.includes('\\') || name === '.' || name === '..' || /[\u0000-\u001f]/.test(name)) throw new Error('The recorded imaging filename is not a supported object name.')
  return name
}
export function originalFilename(image: ImageRecord) { return `${safeName(image.img_source)}.${safeName(image.file_type)}` }
export function originalFileUrl(image: ImageRecord) { return `https://storage.googleapis.com/${bucket}/${prefix}nifti/${encodeURIComponent(originalFilename(image))}` }
export function cloudMetadataUrl(path: string, media = true) { return `https://storage.googleapis.com/storage/v1/b/${bucket}/o/${encodeURIComponent(prefix + path)}${media ? '?alt=media' : '?fields=name,size,contentType,md5Hash'}` }

let active = 0
const waiting: (() => void)[] = []
async function limited<T>(callback: () => Promise<T>) {
  if (active >= 4) await new Promise<void>(resolve => waiting.push(resolve))
  active++
  try { return await callback() } finally { active--; waiting.shift()?.() }
}
export async function cloudJson<T>(path: string, media = true): Promise<T> {
  return limited(async () => {
    const response = await fetch(cloudMetadataUrl(path, media), { signal: AbortSignal.timeout(20_000) })
    if (response.status === 404) throw new MissingCloudObject('The requested cloud object is unavailable.')
    if (!response.ok) throw new Error('Imaging metadata could not be checked. Please retry.')
    const reader = response.body?.getReader()
    if (!reader) throw new Error('Imaging metadata could not be read.')
    const chunks: Uint8Array[] = []; let size = 0
    while (true) { const {done, value} = await reader.read(); if (done) break; size += value.byteLength; if (size > 512_000) { await reader.cancel(); throw new Error('Imaging metadata exceeded the retrieval limit.') }; chunks.push(value) }
    const body = new Uint8Array(size); let offset = 0
    for (const chunk of chunks) { body.set(chunk, offset); offset += chunk.length }
    return JSON.parse(new TextDecoder().decode(body)) as T
  })
}
export function validateVolume(info: VolumeInfo) {
  const scale = info.scales?.[0]
  if (!['image','segmentation'].includes(info.type) || !scale || !Number.isInteger(info.num_channels) || info.num_channels < 1 || !['size','resolution'].every(key => { const values = scale[key as 'size' | 'resolution']; return Array.isArray(values) && values.length === 3 && values.every(value => Number.isFinite(value) && value > 0) }) || (scale.voxel_offset && (scale.voxel_offset.length !== 3 || !scale.voxel_offset.every(Number.isFinite)))) throw new Error('The stored volume metadata is not supported. The original file remains available.')
  return info
}
export function validateNormalization(norm: Normalization) {
  const values = [norm.min, norm.max, norm.lower, norm.upper]
  if (!values.every(Number.isFinite) || norm.min >= norm.max || norm.lower >= norm.upper || norm.lower < norm.min || norm.upper > norm.max) {
    throw new UnusableCloudVolume('The stored volume has no usable intensity range.')
  }
  return norm
}
export async function getViewerMetadata(source: string): Promise<ViewerMetadata> {
  safeName(source)
  const info = validateVolume(await cloudJson<VolumeInfo>(`precomputed/${source}/info`))
  const warnings: string[] = []
  let normalization: Normalization | undefined
  if (info.type !== 'segmentation') {
    try {
      normalization = validateNormalization(await cloudJson<Normalization>(`precomputed/${source}/norm.json`))
    } catch (error) {
      if (error instanceof UnusableCloudVolume) throw error
      if (error instanceof MissingCloudObject) warnings.push('Stored contrast normalization is unavailable; Neuroglancer’s default contrast will be used.')
      else warnings.push('Stored contrast normalization could not be checked; Neuroglancer’s default contrast will be used.')
    }
  }
  return { info, normalization, warnings }
}
export function useViewerMetadata(image: ImageRecord) {
  return useQuery({ queryKey: ['volume-metadata', image.img_source], queryFn: () => getViewerMetadata(image.img_source), retry: false, staleTime: 15 * 60_000 })
}
export function useOriginalFileMetadata(filename: string) {
  return useQuery({
    queryKey: ['original-file', filename],
    queryFn: () => cloudJson<OriginalFileMetadata>(`nifti/${filename}`, false),
    enabled: !!filename,
    retry: false,
    staleTime: 15 * 60_000,
  })
}
export function compatibleVolumes(image: VolumeInfo, labels: VolumeInfo) {
  if (labels.type !== 'segmentation') return false
  const a=image.scales[0], b=labels.scales[0]
  return a.size.every((value,i) => value === b.size[i]) && a.resolution.every((value,i) => Math.abs(value - b.resolution[i]) <= Math.max(1e-6, Math.abs(value) * 1e-6)) && [0,1,2].every(i => (a.voxel_offset?.[i] ?? 0) === (b.voxel_offset?.[i] ?? 0))
}
