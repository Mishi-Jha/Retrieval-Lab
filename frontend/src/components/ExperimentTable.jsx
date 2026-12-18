import { configLabel, pct } from '../lib.js'

/** Metrics table; doubles as the accessible table view of the dashboard charts. */
export default function ExperimentTable({ experiments, selectedId, onSelect }) {
  const best = (key, higher = true) => {
    const values = experiments.map((e) => e.metrics[key])
    return higher ? Math.max(...values) : Math.min(...values)
  }
  const bests = { precision: best('precision'), recall: best('recall'), mrr: best('mrr'), latency_mean_ms: best('latency_mean_ms', false) }
  const cell = (e, key, format) => (
    <td className={`py-2 text-right tabular-nums ${e.metrics[key] === bests[key] && experiments.length > 1 ? 'font-semibold text-emerald-700' : ''}`}>
      {format(e.metrics[key])}
    </td>
  )

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="text-left text-xs text-slate-500">
          <tr>
            <th className="pb-2 font-medium">Index</th>
            <th className="pb-2 font-medium">Configuration</th>
            <th className="pb-2 font-medium">Method</th>
            <th className="pb-2 text-right font-medium">P@K</th>
            <th className="pb-2 text-right font-medium">R@K</th>
            <th className="pb-2 text-right font-medium">MRR</th>
            <th className="pb-2 text-right font-medium">Latency</th>
            <th className="pb-2 text-right font-medium">Split</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {experiments.map((e) => (
            <tr
              key={e.id}
              onClick={() => onSelect(e.id)}
              className={`cursor-pointer ${e.id === selectedId ? 'bg-indigo-50' : 'hover:bg-slate-50'}`}
            >
              <td className="py-2 font-medium text-slate-800">{e.index_name}</td>
              <td className="py-2 text-xs text-slate-500">{configLabel(e)}</td>
              <td className="py-2">
                {e.search_method}
                {e.alpha !== null && <span className="text-xs text-slate-400"> α={e.alpha}</span>}
                <span className="text-xs text-slate-400"> k={e.top_k}</span>
              </td>
              {cell(e, 'precision', pct)}
              {cell(e, 'recall', pct)}
              {cell(e, 'mrr', (v) => v.toFixed(3))}
              {cell(e, 'latency_mean_ms', (v) => `${v} ms`)}
              <td className="py-2 text-right tabular-nums text-slate-500">{e.metrics.unanswerable_queries}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-xs text-slate-400">
        Best value per metric in green. “Split” = queries whose answer no single chunk contains. Click a row for per-query details.
      </p>
    </div>
  )
}
