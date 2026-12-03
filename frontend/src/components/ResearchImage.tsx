import { useEffect, useState } from 'react'
import { Icon } from './Icon'

type PreviewStatus =
  | 'loading'
  | 'visible'
  | 'unusable'
  | 'unavailable'
  | 'load-error'
  | 'unverified'

export function ResearchImage({
  src,
  alt,
  priority = false,
}: {
  src: string | null
  alt: string
  priority?: boolean
}) {
  const [status, setStatus] = useState<PreviewStatus>(src ? 'loading' : 'unavailable')
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    setStatus(src ? 'loading' : 'unavailable')
  }, [src, attempt])

  function inspectImage(image: HTMLImageElement) {
    try {
      const width = Math.min(image.naturalWidth, 256)
      const height = Math.min(image.naturalHeight, 256)
      const canvas = document.createElement('canvas')
      canvas.width = width
      canvas.height = height
      const context = canvas.getContext('2d', { willReadFrequently: true })
      if (!context) {
        setStatus('unverified')
        return
      }
      context.drawImage(image, 0, 0, width, height)
      const pixels = context.getImageData(0, 0, width, height).data
      let visiblePixels = 0
      let maxLuminance = 0
      for (let index = 0; index < pixels.length; index += 4) {
        if (pixels[index + 3] < 16) continue
        const luminance = pixels[index] * 0.2126 + pixels[index + 1] * 0.7152 + pixels[index + 2] * 0.0722
        maxLuminance = Math.max(maxLuminance, luminance)
        if (luminance > 8) visiblePixels += 1
      }
      const pixelCount = width * height
      setStatus(maxLuminance > 8 && visiblePixels / pixelCount >= 0.001 ? 'visible' : 'unusable')
    } catch {
      setStatus('unverified')
    }
  }

  if (!src || status === 'unusable' || status === 'unavailable' || status === 'load-error' || status === 'unverified')
    return (
      <div className="image-unavailable-wrap">
        <div className="image-unavailable" role="img" aria-label="Research preview unavailable">
          <Icon name="layers" />
          <span>
            {!src
              ? 'No thumbnail was recorded.'
              : status === 'unusable'
                ? 'Stored thumbnail contains no visible image data.'
                : status === 'load-error'
                  ? 'Thumbnail retrieval failed temporarily.'
                  : status === 'unverified'
                    ? 'Thumbnail loaded but its image content could not be verified.'
                    : ''}
          </span>
        </div>
        {src && (status === 'load-error' || status === 'unverified') && (
          <button className="preview-retry" type="button" onClick={() => setAttempt((value) => value + 1)}>
            Retry preview
          </button>
        )}
      </div>
    )
  return (
    <img
      key={`${src}-${attempt}`}
      src={src}
      alt={alt}
      crossOrigin="anonymous"
      loading={priority ? 'eager' : 'lazy'}
      decoding="async"
      onLoad={(event) => inspectImage(event.currentTarget)}
      onError={() => setStatus('load-error')}
    />
  )
}
