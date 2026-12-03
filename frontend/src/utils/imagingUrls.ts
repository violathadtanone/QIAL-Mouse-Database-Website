const BUCKET = 'qial-mri-data'
const PREFIX = 'completedfiles/azurefiles/'
export function thumbnailUrl(filename: string | null): string | null {
  if (
    !filename ||
    filename.includes('/') ||
    filename.includes('\\') ||
    filename === '.' ||
    filename === '..'
  )
    return null
  const objectName = `${PREFIX}thumbnails/${filename}`
  return `https://storage.googleapis.com/storage/v1/b/${BUCKET}/o/${encodeURIComponent(objectName)}?alt=media`
}
