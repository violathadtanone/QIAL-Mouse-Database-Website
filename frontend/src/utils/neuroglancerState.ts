import type { ImageRecord } from '../types/research'
import { cloudJson, compatibleVolumes, getViewerMetadata, type ViewerMetadata } from '../data/imagingAvailability'

export function viewerState(image: ImageRecord, metadata: ViewerMetadata, segmentation?: {image: ImageRecord; metadata: ViewerMetadata; segments: string[]}) {
  const first = metadata.info.scales[0]
  const source = (name: string, properties: boolean) => ({ url: `precomputed://gs://qial-mri-data/completedfiles/azurefiles/precomputed/${name}`, subsources: properties ? {default:true,properties:true} : {default:true}, enableDefaultSubsources:false })
  const primary: Record<string, unknown> = { type: metadata.info.type, name: image.img_source, source: source(image.img_source, metadata.info.type === 'segmentation'), visible: true }
  const norm = metadata.normalization
  if (norm) primary.shaderControls = { normalized: { range: [norm.lower,norm.upper], window: [norm.min,norm.max] } }
  if (metadata.info.type === 'image' && metadata.info.num_channels === 3 && norm?.colorSpace === 'rgb') primary.shader = '#uicontrol invlerp r(channel=0)\n#uicontrol invlerp g(channel=1)\n#uicontrol invlerp b(channel=2)\nvoid main() { emitRGB(vec3(r(), g(), b())); }'
  if (metadata.info.type === 'segmentation') primary.selectedAlpha = 0.5
  const layers: Record<string, unknown>[] = [primary]
  if (segmentation) layers.push({ type:'segmentation', name:segmentation.image.img_source, source:source(segmentation.image.img_source,true), visible:true, selectedAlpha:0.35, notSelectedAlpha:0.1, colorSeed:1557235359, segments:segmentation.segments })
  return { dimensions: Object.fromEntries(['x','y','z'].map((axis,i) => [axis,[first.resolution[i] * 1e-9,'m']])), position:first.size.map((size,i) => (first.voxel_offset?.[i] ?? 0) + size / 2), crossSectionScale:1, projectionScale:512, layout:'4panel', selectedLayer:{visible:true,layer:image.img_source}, layers }
}
export async function prepareNeuroglancer(image: ImageRecord, images: ImageRecord[], metadata: ViewerMetadata, overlay: boolean) {
  const warnings = [...metadata.warnings]
  let segmentation: Parameters<typeof viewerState>[2]
  if (overlay && image.label_image && metadata.info.type !== 'segmentation') {
    const label = images.find(candidate => candidate.image_id === image.label_image)
    if (!label || label.animal_id !== image.animal_id) warnings.push('The recorded segmentation association could not be verified. Opening the scan without an overlay.')
    else {
      try {
        const labelMetadata = await getViewerMetadata(label.img_source)
        if (!compatibleVolumes(metadata.info,labelMetadata.info)) warnings.push('The segmentation’s stored dimensions, resolution, or bounds differ. Opening without an overlay.')
        else {
          let segments: string[] = []
          if (labelMetadata.info.segment_properties) {
            try {
              const propertyPath = labelMetadata.info.segment_properties
              if (propertyPath !== 'segmentation') throw new Error('Unrecognized properties path')
              const properties = await cloudJson<{inline?:{ids?:string[]}}>(`precomputed/${label.img_source}/${propertyPath}/info`)
              segments = (properties.inline?.ids ?? []).filter(id => /^\d+$/.test(id)).slice(0,8)
            } catch { warnings.push('Segmentation labels could not be retrieved; use the viewer’s segment selection controls.') }
          }
          segmentation = {image:label, metadata:labelMetadata, segments}
        }
      } catch { warnings.push('Segmentation is temporarily unavailable. Opening the scan without an overlay.') }
    }
  }
  const state = viewerState(image,metadata,segmentation)
  return { url:'https://neuroglancer-demo.appspot.com/#!'+encodeURIComponent(JSON.stringify(state)), state, warnings }
}
