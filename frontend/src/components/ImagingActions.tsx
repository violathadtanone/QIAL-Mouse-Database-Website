import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import type { ImageRecord } from '../types/research'
import { cloudJson, MissingCloudObject, originalFilename, originalFileUrl, UnusableCloudVolume, useViewerMetadata } from '../data/imagingAvailability'
import { isDerivedSegmentationRecord } from '../data/prototypeImaging'
import { prepareNeuroglancer } from '../utils/neuroglancerState'

export function ImagingActions({ image, images, details = true, detailsLabel = 'View Record' }: { image: ImageRecord; images: ImageRecord[]; details?: boolean; detailsLabel?: string }) {
  const metadata = useViewerMetadata(image)
  const isSegmentation = isDerivedSegmentationRecord(image)
  const [busy,setBusy] = useState(false), [notice,setNotice] = useState(''), [overlay,setOverlay] = useState(true)
  const [prepared,setPrepared] = useState<string | null>(null)
  let fileUrl: string | null = null, filename = ''
  try { fileUrl=originalFileUrl(image); filename=originalFilename(image) } catch { fileUrl=null; filename='' }
  const original = useQuery({
    queryKey: ['original-file', filename],
    queryFn: () => cloudJson<{ name: string }>(`nifti/${filename}`, false),
    enabled: !!filename,
    retry: false,
    staleTime: 15 * 60_000,
  })
  async function openViewer() {
    if (!metadata.data) return
    // Reserve the user-initiated tab before awaiting optional segmentation metadata.
    const tab = window.open('about:blank','_blank')
    if (tab) tab.opener = null
    setBusy(true); setNotice(''); setPrepared(null)
    try {
      const result = await prepareNeuroglancer(image,images,metadata.data,overlay)
      setNotice(result.warnings.join(' '))
      if (tab) tab.location.replace(result.url); else { setPrepared(result.url); setNotice([result.warnings.join(' '),'Your browser blocked the new tab. Use the prepared viewer link.'].filter(Boolean).join(' ')) }
    } catch (error) {
      tab?.close()
      setNotice(error instanceof Error ? error.message : 'The viewer could not be prepared. Please retry.')
    }
    finally { setBusy(false) }
  }
  const availability = metadata.isPending
    ? 'Checking interactive data…'
    : metadata.isSuccess
      ? 'Interactive visualization available'
      : metadata.error instanceof UnusableCloudVolume
        ? `${isSegmentation ? 'Segmentation' : 'MRI'} visualization unavailable — the stored volume has no usable intensity range.`
        : metadata.error instanceof MissingCloudObject
          ? `${isSegmentation ? 'Segmentation' : 'MRI'} visualization unavailable — precomputed volume not found.`
          : 'Interactive visualization availability could not be checked.'
  const originalMessage = !filename
    ? 'Original-file link unavailable.'
    : original.isPending
      ? 'Checking original file…'
      : original.error instanceof MissingCloudObject
        ? 'Original file unavailable.'
        : original.isError
          ? 'Original-file availability could not be checked.'
          : ''
  return <div className="imaging-actions">
    <p className={`availability ${metadata.isSuccess ? 'availability-ready' : ''}`} role="status">{availability}</p>
    {metadata.isError && !(metadata.error instanceof MissingCloudObject) && !(metadata.error instanceof UnusableCloudVolume) && <button className="text-button" onClick={() => void metadata.refetch()}>Retry availability check</button>}
    {original.isError && !(original.error instanceof MissingCloudObject) && <button className="text-button" onClick={() => void original.refetch()}>Retry original-file check</button>}
    {image.label_image && !isSegmentation && <label className="overlay-choice"><input type="checkbox" checked={overlay} onChange={event => setOverlay(event.target.checked)} /> Include compatible segmentation overlay</label>}
    <div className="scan-actions-row">
      <button className="button button-primary" disabled={!metadata.data || busy} onClick={() => void openViewer()}>{busy ? 'Preparing viewer…' : 'Open in Neuroglancer'}</button>
      {fileUrl && original.isSuccess ? <a className="button button-outline" href={fileUrl} download={filename}>{image.file_type.startsWith('nii') ? 'Download NIfTI' : 'Download Original'}</a> : <span className="small-copy" role="status">{originalMessage}</span>}
      {details && <Link className="text-link" to={`/imaging/${encodeURIComponent(image.image_id)}`}>{detailsLabel}</Link>}
    </div>
    {notice && <p className="action-notice" role="status">{notice}</p>}
    {prepared && <a className="text-link" href={prepared} target="_blank" rel="noreferrer">Open prepared Neuroglancer viewer →</a>}
  </div>
}
