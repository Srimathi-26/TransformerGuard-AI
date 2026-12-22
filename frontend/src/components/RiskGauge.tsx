export function RiskGauge({ score, category }: { score: number; category: string }) {
  const clamped = Math.max(0, Math.min(100, score))
  const radius = 78
  const circumference = Math.PI * radius
  const dashOffset = circumference - (clamped / 100) * circumference

  const color =
    clamped >= 70 ? '#DC2626' : clamped >= 40 ? '#7C3AED' : '#16A34A'

  return (
    <div className="flex flex-col items-center justify-center">
      <svg viewBox="0 0 200 115" className="w-56 h-auto overflow-visible">
        <path
          d="M 22 100 A 78 78 0 0 1 178 100"
          fill="none"
          stroke="#E2E8F0"
          strokeWidth="16"
          strokeLinecap="round"
        />
        <path
          d="M 22 100 A 78 78 0 0 1 178 100"
          fill="none"
          stroke={color}
          strokeWidth="16"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={dashOffset}
          style={{ transition: 'stroke-dashoffset 0.7s ease, stroke 0.4s ease' }}
        />
        <text
          x="100"
          y="80"
          textAnchor="middle"
          className="fill-[#111827] font-bold"
          fontSize="30"
        >
          {clamped.toFixed(1)}
        </text>
        <text
          x="100"
          y="102"
          textAnchor="middle"
          fontSize="11"
          fontWeight="600"
          fill={color}
        >
          {category.toUpperCase()} RISK / 100
        </text>
        <text x="18" y="114" fontSize="9" fill="#64748B">0</text>
        <text x="95" y="14" fontSize="9" fill="#64748B">50</text>
        <text x="172" y="114" fontSize="9" fill="#64748B">100</text>
      </svg>
    </div>
  )
}
