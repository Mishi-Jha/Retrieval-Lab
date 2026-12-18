// Lightweight HTML bar charts for comparing experiments (no chart library needed).
// Colors: the first three slots of the validated default categorical palette.
import { useState } from 'react'
import { experimentLabel } from '../lib.js'

const SERIES = [
  { key: 'precision', label: 'Precision@K', color: '#257de0' },
  { key: 'recall', label: 'Recall@K', color: '#f47230' },
  { key: 'mrr', label: 'MRR', color: '#00b894' },
]

const TICKS = [0, 0.25, 0.5, 0.75, 1]
const LABEL_WIDTH = 'w-56'
const LATENCY_LABEL_ROOM = 'mr-16' // right margin so bar-end labels never wrap

/** Tooltip that follows the pointer inside a relatively positioned container. */
function useTooltip() {
  const [tip, setTip] = useState(null)
  const bind = (content) => ({
    onMouseMove: (e) => {
      const box = e.currentTarget.closest('[data-chart]').getBoundingClientRect()
      setTip({ content, x: e.clientX - box.left, y: e.clientY - box.top })
    },
    onMouseLeave: () => setTip(null),
  })
  const node = tip && (
    <div
      className="pointer-events-none absolute z-10 rounded-md bg-slate-900 px-2.5 py-1.5 text-xs whitespace-nowrap text-white shadow-lg"
      style={{ left: tip.x + 12, top: tip.y + 12 }}
    >
      {tip.content}
    </div>
  )
  return { bind, node }
}

function Legend({ series }) {
  return (
    <div className="mb-3 flex flex-wrap gap-4 text-xs text-slate-600">
      {series.map((s) => (
        <span key={s.key} className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm" style={{ background: s.color }} />
          {s.label}
        </span>
      ))}
    </div>
  )
}

function Axis({ ticks, format, reserve = '' }) {
  return (
    <div className="flex">
      <div className={`${LABEL_WIDTH} shrink-0`} />
      <div className={`relative h-5 flex-1 text-[11px] whitespace-nowrap text-slate-400 ${reserve}`}>
        {ticks.map((t, i) => (
          <span
            key={t}
            className="absolute top-1"
            style={{ left: `${(t / ticks[ticks.length - 1]) * 100}%`, transform: i === 0 ? 'none' : i === ticks.length - 1 ? 'translateX(-100%)' : 'translateX(-50%)' }}
          >
            {format(t)}
          </span>
        ))}
      </div>
    </div>
  )
}

function Gridlines({ ticks }) {
  return ticks.map((t) => (
    <span key={t} className="absolute inset-y-0 w-px bg-slate-100" style={{ left: `${(t / ticks[ticks.length - 1]) * 100}%` }} />
  ))
}

/** Grouped horizontal bars: one row per experiment, one bar per quality metric (0–1 scale). */
export function MetricBars({ experiments, onSelect }) {
  const { bind, node } = useTooltip()
  return (
    <div data-chart className="relative">
      <Legend series={SERIES} />
      <div className="space-y-3">
        {experiments.map((e) => (
          <div key={e.id} className="flex items-center">
            <button
              type="button"
              onClick={() => onSelect?.(e.id)}
              className={`${LABEL_WIDTH} shrink-0 truncate pr-3 text-left text-xs text-slate-700 hover:text-indigo-700`}
              title={experimentLabel(e)}
            >
              {experimentLabel(e)}
            </button>
            <div className="relative flex-1 space-y-0.5 py-0.5">
              <Gridlines ticks={TICKS} />
              {SERIES.map((s) => {
                const value = e.metrics[s.key]
                return (
                  <div key={s.key} className="relative h-2.5" {...bind(<>{experimentLabel(e)}<br />{s.label}: <b>{value.toFixed(3)}</b></>)}>
                    {/* hit target is the full row; the mark is the bar */}
                    <div className="h-full rounded-r" style={{ width: `${Math.max(value * 100, 0.5)}%`, background: s.color }} />
                  </div>
                )
              })}
            </div>
          </div>
        ))}
      </div>
      <Axis ticks={TICKS} format={(t) => t.toFixed(2)} />
      {node}
    </div>
  )
}

function niceMax(value) {
  if (value <= 0) return 1
  const magnitude = 10 ** Math.floor(Math.log10(value))
  return [1, 2, 2.5, 5, 10].map((m) => m * magnitude).find((m) => m >= value)
}

/** Single-series horizontal bars for mean latency, with p95 in the tooltip. */
export function LatencyBars({ experiments, onSelect }) {
  const { bind, node } = useTooltip()
  const max = niceMax(Math.max(...experiments.map((e) => e.metrics.latency_mean_ms)))
  const ticks = [0, max / 2, max] // few ticks: the plot is narrow
  return (
    <div data-chart className="relative">
      <div className="space-y-1.5">
        {experiments.map((e) => {
          const m = e.metrics
          return (
            <div key={e.id} className="flex items-center">
              <button
                type="button"
                onClick={() => onSelect?.(e.id)}
                className={`${LABEL_WIDTH} shrink-0 truncate pr-3 text-left text-xs text-slate-700 hover:text-indigo-700`}
                title={experimentLabel(e)}
              >
                {experimentLabel(e)}
              </button>
              <div
                className={`relative flex h-4 flex-1 items-center ${LATENCY_LABEL_ROOM}`}
                {...bind(<>{experimentLabel(e)}<br />mean <b>{m.latency_mean_ms} ms</b> · p50 {m.latency_p50_ms} ms · p95 {m.latency_p95_ms} ms</>)}
              >
                <Gridlines ticks={ticks} />
                <div className="relative h-3 rounded-r" style={{ width: `${Math.max((m.latency_mean_ms / max) * 100, 0.5)}%`, background: SERIES[0].color }} />
                {/* value label sits past the bar end, in the reserved right margin */}
                <span className="absolute ml-1.5 text-[11px] whitespace-nowrap tabular-nums text-slate-500" style={{ left: `${(m.latency_mean_ms / max) * 100}%` }}>
                  {m.latency_mean_ms} ms
                </span>
              </div>
            </div>
          )
        })}
      </div>
      <Axis ticks={ticks} format={(t) => `${+t.toFixed(1)} ms`} reserve={LATENCY_LABEL_ROOM} />
      {node}
    </div>
  )
}
