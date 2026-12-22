import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { BrainCircuit, ArrowUpRight, ArrowDownRight, Minus } from 'lucide-react'
import type { ContributingFactor } from '../types'
import { Card, SourceBadge } from './ui'

export function ExplainableAI({
  factors,
  modelSource,
  isSimulated,
  recommendedAction,
}: {
  factors: ContributingFactor[]
  modelSource: string
  isSimulated: boolean
  recommendedAction: string
}) {
  const chartData = factors.map((f) => ({
    name: f.label.length > 22 ? `${f.label.slice(0, 20)}…` : f.label,
    fullLabel: f.label,
    contribution: f.contribution,
    direction: f.direction,
  }))

  const isLocalPerturbation = modelSource.includes('MODEL')

  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div className="flex items-center gap-2.5">
          <div className="h-9 w-9 rounded-xl bg-electric/10 text-electric flex items-center justify-center">
            <BrainCircuit className="h-5 w-5" />
          </div>
          <div>
            <h3 className="text-sm font-bold tracking-wide text-navy uppercase">
              Why Is This Transformer At Risk?
            </h3>
            <p className="text-xs text-slate-500">
              {isLocalPerturbation
                ? 'Per-prediction feature contribution (probability delta vs cohort median baseline, in percentage points).'
                : 'Heuristic demo factor weights (train an ML model for real probability perturbation explanations).'}
            </p>
          </div>
        </div>
        <SourceBadge source={modelSource} isSynthetic={isSimulated} />
      </div>

      {factors.length === 0 ? (
        <p className="text-sm text-slate-500 py-6 text-center">
          No contributing factor breakdown available yet. Run AI predictions to generate per-transformer explanations.
        </p>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={chartData}
                layout="vertical"
                margin={{ top: 4, right: 20, left: 10, bottom: 4 }}
              >
                <XAxis type="number" tick={{ fontSize: 11, fill: '#64748B' }} />
                <YAxis
                  dataKey="name"
                  type="category"
                  width={130}
                  tick={{ fontSize: 11, fill: '#334155' }}
                />
                <Tooltip
                  formatter={(v: number) => [
                    `${v > 0 ? '+' : ''}${v.toFixed(2)} ${isLocalPerturbation ? 'pts' : 'weight'}`,
                    'Impact',
                  ]}
                  contentStyle={{ borderRadius: 10, borderColor: '#E2E8F0', fontSize: 12 }}
                />
                <Bar dataKey="contribution" radius={[0, 6, 6, 0]}>
                  {chartData.map((entry, idx) => (
                    <Cell
                      key={idx}
                      fill={
                        entry.contribution > 0.3
                          ? '#DC2626'
                          : entry.contribution < -0.3
                          ? '#16A34A'
                          : '#94A3B8'
                      }
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="space-y-2.5">
            {factors.map((f) => (
              <div
                key={f.feature}
                className="flex items-start gap-2.5 rounded-xl bg-slate-50 border border-slate-200/70 px-3 py-2.5"
              >
                {f.direction === 'increases_risk' ? (
                  <ArrowUpRight className="h-4 w-4 text-red-600 shrink-0 mt-0.5" />
                ) : f.direction === 'decreases_risk' ? (
                  <ArrowDownRight className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
                ) : (
                  <Minus className="h-4 w-4 text-slate-400 shrink-0 mt-0.5" />
                )}
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-slate-800">{f.label}</span>
                    <span
                      className={`text-xs font-bold ${
                        f.contribution > 0.3
                          ? 'text-red-600'
                          : f.contribution < -0.3
                          ? 'text-emerald-600'
                          : 'text-slate-500'
                      }`}
                    >
                      {f.contribution > 0 ? '+' : ''}
                      {f.contribution.toFixed(1)} {isLocalPerturbation ? 'pts' : ''}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 mt-0.5">{f.explanation}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="mt-5 rounded-xl bg-navy text-white p-4">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-blue-300 mb-1">
          AI Recommended Action
        </p>
        <p className="text-sm leading-relaxed text-slate-100">{recommendedAction}</p>
        <p className="text-[11px] text-slate-400 mt-1.5">
          Advisory note: All AI recommendations must be reviewed and approved by an authorized DISCOM engineer.
        </p>
      </div>
    </Card>
  )
}
