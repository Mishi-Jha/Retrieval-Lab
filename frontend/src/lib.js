// Non-component helpers shared across pages.
import { useCallback, useEffect, useRef, useState } from 'react'

/** Load data from an async function. Re-runs when `deps` change or `reload()` is called. */
export function useResource(loader, deps = []) {
  const [state, setState] = useState({ data: null, error: null, loading: true })
  const [version, setVersion] = useState(0)
  const loaderRef = useRef(loader)

  useEffect(() => {
    loaderRef.current = loader
  })

  useEffect(() => {
    let cancelled = false
    loaderRef
      .current()
      .then((data) => !cancelled && setState({ data, error: null, loading: false }))
      .catch((error) => !cancelled && setState((s) => ({ ...s, error, loading: false })))
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [version, ...deps])

  const reload = useCallback(() => setVersion((v) => v + 1), [])
  return { ...state, reload }
}

export function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

export function shortModel(name) {
  return name.split('/').pop()
}

export function configLabel(index) {
  return `${index.chunking_strategy} ${index.chunk_size}/${index.chunk_overlap} · ${shortModel(index.embedding_model)}`
}

export const pct = (v) => `${(v * 100).toFixed(1)}%`

export function experimentLabel(e) {
  return `${e.index_name} · ${e.search_method}${e.alpha !== null ? ` α=${e.alpha}` : ''}`
}
