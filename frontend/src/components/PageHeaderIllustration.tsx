type PageHeaderIllustrationVariant =
  'database' | 'imaging' | 'analysis' | 'home'

export function PageHeaderIllustration({
  variant,
  className,
}: {
  variant: PageHeaderIllustrationVariant
  className?: string
}) {
  return (
    <svg
      className={`page-header-illustration page-header-illustration-${variant}${className ? ` ${className}` : ''}`}
      viewBox={variant === 'home' ? '0 0 520 110' : '0 0 520 260'}
      preserveAspectRatio="xMidYMid meet"
      aria-hidden="true"
      focusable="false"
    >
      <defs>
        <linearGradient id={`header-art-line-${variant}`} x1="0" x2="1">
          <stop offset="0" stopColor="#00B9F2" />
          <stop offset="0.52" stopColor="#23D9A0" />
          <stop offset="1" stopColor="#F65DB3" />
        </linearGradient>
        <radialGradient id={`header-art-glow-${variant}`}>
          <stop offset="0" stopColor="#3478F6" stopOpacity=".4" />
          <stop offset="1" stopColor="#3478F6" stopOpacity="0" />
        </radialGradient>
      </defs>
      {variant !== 'home' && (
        <ellipse
          cx="278"
          cy="130"
          rx="210"
          ry="115"
          fill={`url(#header-art-glow-${variant})`}
        />
      )}
      {variant === 'database' && (
        <g fill="none" strokeLinecap="round" strokeLinejoin="round">
          <path
            d="M92 154 150 91l78 27 66-58 78 54 42-19M150 91l6 91 72-64 39 73 27-131M156 182l93 37 39-48 84-57 14 67M228 118l110-4 36 58"
            stroke={`url(#header-art-line-${variant})`}
            strokeOpacity=".62"
            strokeWidth="1.5"
          />
          <path
            d="m92 154 64 28 93 37m-21-101 110-4 58 61m-96-115 30 54"
            stroke="#A5A5C8"
            strokeOpacity=".24"
            strokeWidth="1"
            strokeDasharray="3 7"
          />
          {[
            [92, 154, '#00B9F2', 5],
            [150, 91, '#23D9A0', 6],
            [156, 182, '#F9D849', 4],
            [228, 118, '#F65DB3', 7],
            [249, 219, '#00B9F2', 5],
            [294, 60, '#F9D849', 5],
            [333, 171, '#23D9A0', 6],
            [372, 114, '#F65DB3', 5],
            [414, 95, '#00B9F2', 4],
            [428, 181, '#F9D849', 5],
          ].map(([cx, cy, color, radius]) => (
            <g key={`${cx}-${cy}`}>
              <circle
                cx={cx}
                cy={cy}
                r={Number(radius) * 2.4}
                fill={String(color)}
                fillOpacity=".08"
                stroke="none"
              />
              <circle
                cx={cx}
                cy={cy}
                r={radius}
                fill={String(color)}
                fillOpacity=".95"
                stroke="#101431"
                strokeOpacity=".65"
                strokeWidth="2"
              />
            </g>
          ))}
        </g>
      )}
      {variant === 'imaging' && (
        <g fill="none" strokeLinecap="round" strokeLinejoin="round">
          <path
            d="M91 137c16-51 63-85 128-90 72-5 148 25 194 74 31 33 35 70 8 96-36 35-110 43-184 23-76-20-132-59-146-103Z"
            fill="#3478F6"
            fillOpacity=".055"
            stroke="#A5A5C8"
            strokeOpacity=".42"
            strokeWidth="1"
          />
          <path
            d="M116 139c16-39 55-66 108-71 60-6 125 20 163 58 26 26 29 55 6 76-30 27-91 33-152 17-62-16-109-46-125-80Z"
            fill="#00B9F2"
            fillOpacity=".055"
            stroke="#00B9F2"
            strokeOpacity=".8"
            strokeWidth="1.5"
          />
          <path
            d="M145 139c16-28 47-46 88-49 47-4 97 15 125 43 20 20 22 40 4 55-22 19-69 23-114 11-47-12-84-33-103-60Z"
            fill="#23D9A0"
            fillOpacity=".06"
            stroke="#23D9A0"
            strokeOpacity=".85"
            strokeWidth="1.5"
          />
          <path
            d="M177 138c15-17 37-27 65-28 32-1 67 11 86 28 14 13 14 27 1 36-16 11-47 13-78 5-33-8-60-21-74-41Z"
            fill="#F65DB3"
            fillOpacity=".07"
            stroke="#F65DB3"
            strokeOpacity=".88"
            strokeWidth="1.5"
          />
          <path
            d="M104 139c48 14 99 23 153 24 61 2 117-8 168-31M122 171c54 14 105 19 153 17 55-2 105-13 151-34M151 104c34 15 70 24 108 26 44 2 85-6 125-24"
            stroke="#F9D849"
            strokeOpacity=".5"
            strokeWidth="1"
            strokeDasharray="2 7"
          />
          <circle cx="266" cy="139" r="4" fill="#F9D849" stroke="none" />
          <circle cx="182" cy="122" r="3" fill="#00B9F2" stroke="none" />
          <circle cx="346" cy="159" r="3" fill="#23D9A0" stroke="none" />
        </g>
      )}
      {variant === 'analysis' && (
        <g fill="none" strokeLinecap="round" strokeLinejoin="round">
          <path
            d="M78 196c51-7 73-87 128-93 54-6 71 60 124 48 36-8 60-61 112-66"
            stroke={`url(#header-art-line-${variant})`}
            strokeOpacity=".78"
            strokeWidth="2"
          />
          <path
            d="M82 216c61-8 84-65 132-66 46-1 70 29 117 17 42-10 67-41 111-43M92 169c43-5 67-46 104-50 47-5 73 44 119 35 36-7 61-42 106-45"
            stroke="#A5A5C8"
            strokeOpacity=".32"
            strokeWidth="1"
            strokeDasharray="3 7"
          />
          {[
            [111, 190, '#00B9F2', 4],
            [151, 145, '#F65DB3', 4],
            [185, 110, '#23D9A0', 5],
            [226, 130, '#F9D849', 4],
            [264, 158, '#00B9F2', 5],
            [302, 151, '#F65DB3', 4],
            [337, 121, '#23D9A0', 5],
            [375, 98, '#F9D849', 4],
            [415, 86, '#00B9F2', 5],
          ].map(([cx, cy, color, radius]) => (
            <g key={`${cx}-${cy}`}>
              <circle
                cx={cx}
                cy={cy}
                r={Number(radius) * 2}
                fill={String(color)}
                fillOpacity=".08"
                stroke="none"
              />
              <circle
                cx={cx}
                cy={cy}
                r={radius}
                fill={String(color)}
                stroke="#101431"
                strokeOpacity=".55"
                strokeWidth="1.5"
              />
            </g>
          ))}
        </g>
      )}
      {variant === 'home' && (
        <g fill="none" strokeLinecap="round" strokeLinejoin="round">
          <path
            d="M24 77c45-5 64-30 106-32 39-2 57 23 89 26 36 4 60-32 101-33 40-1 59 30 94 31 35 1 55-18 82-24"
            stroke={`url(#header-art-line-${variant})`}
            strokeOpacity=".42"
            strokeWidth="1.5"
          />
          <path
            d="M34 88c43-4 68-24 105-25 37-1 56 21 90 21 41 0 59-30 97-30 38 0 63 27 96 26 33-1 55-17 71-22"
            stroke="#A5A5C8"
            strokeOpacity=".24"
            strokeWidth="1"
            strokeDasharray="2 7"
          />
          <path
            d="M53 67c29-4 51-19 76-18 36 1 61 28 90 29 31 1 61-30 96-31 35-1 61 19 86 19 37 0 59-13 77-20"
            stroke="#3478F6"
            strokeOpacity=".25"
            strokeWidth="1"
          />
          <path
            d="M127 45c-8 9-10 17-5 25m128 2c8-12 19-19 33-24m124 21c7-10 15-16 27-19"
            stroke="#A5A5C8"
            strokeOpacity=".32"
            strokeWidth=".9"
          />
          {[
            [75, 69, '#00B9F2', 2.2],
            [131, 45, '#23D9A0', 2.3],
            [202, 68, '#F9D849', 2.1],
            [255, 72, '#F65DB3', 2.4],
            [320, 38, '#3478F6', 2.3],
            [375, 66, '#23D9A0', 2.1],
            [427, 66, '#00B9F2', 2.3],
            [476, 50, '#F9D849', 2.1],
          ].map(([cx, cy, color, radius]) => (
            <g key={`${cx}-${cy}`}>
              <circle
                cx={cx}
                cy={cy}
                r={Number(radius) * 1.8}
                fill={String(color)}
                fillOpacity=".06"
                stroke="none"
              />
              <circle
                cx={cx}
                cy={cy}
                r={radius}
                fill={String(color)}
                fillOpacity=".68"
                stroke="none"
              />
            </g>
          ))}
        </g>
      )}
    </svg>
  )
}
