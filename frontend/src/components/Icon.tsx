import type { SVGProps } from 'react'
type IconName =
  | 'arrow'
  | 'external'
  | 'brain'
  | 'dna'
  | 'activity'
  | 'layers'
  | 'sparkle'
  | 'grid'
  | 'menu'
  | 'close'
  | 'chevron'
  | 'search'
  | 'check'
const shapes: Record<IconName, React.ReactNode> = {
  arrow: (
    <>
      <path d="M4 12h15M13 6l6 6-6 6" />
    </>
  ),
  external: (
    <>
      <path d="M14 4h6v6M20 4l-9 9M10 5H5v14h14v-5" />
    </>
  ),
  brain: (
    <>
      <path d="M12 6c-2-5-8-2-7 2-4 1-3 6 0 7-1 5 5 7 7 3M12 6c2-5 8-2 7 2 4 1 3 6 0 7 1 5-5 7-7 3V6M7 9c3 0 3 4 1 5M17 9c-3 0-3 4-1 5" />
    </>
  ),
  dna: (
    <>
      <path d="M6 3c0 8 12 10 12 18M18 3c0 8-12 10-12 18M7 5h10M9 9h6M9 15h6M7 19h10" />
    </>
  ),
  activity: (
    <>
      <path d="M2 12h5l3-8 4 16 3-8h5" />
    </>
  ),
  layers: (
    <>
      <path d="m12 3 10 5-10 5L2 8l10-5ZM3 12l9 5 9-5M3 17l9 5 9-5" />
    </>
  ),
  sparkle: (
    <>
      <path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5L12 3ZM20 2v4M18 4h4" />
    </>
  ),
  grid: (
    <>
      <rect x="3" y="3" width="7" height="7" rx="1" />
      <rect x="14" y="3" width="7" height="7" rx="1" />
      <rect x="3" y="14" width="7" height="7" rx="1" />
      <rect x="14" y="14" width="7" height="7" rx="1" />
    </>
  ),
  menu: <path d="M4 6h16M4 12h16M4 18h16" />,
  close: <path d="m6 6 12 12M18 6 6 18" />,
  chevron: <path d="m9 5 7 7-7 7" />,
  search: (
    <>
      <circle cx="10" cy="10" r="6" />
      <path d="m15 15 6 6" />
    </>
  ),
  check: <path d="m5 12 4 4L19 6" />,
}
export function Icon({
  name,
  ...props
}: SVGProps<SVGSVGElement> & { name: IconName }) {
  return (
    <svg
      width="20"
      height="20"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.65"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      {...props}
    >
      {shapes[name]}
    </svg>
  )
}
