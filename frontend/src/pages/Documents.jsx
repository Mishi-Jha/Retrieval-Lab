import { useRef, useState } from 'react'
import { api } from '../api.js'
import { Badge, Button, Card, Empty, ErrorBanner, Spinner } from '../components/ui.jsx'
import { formatBytes, useResource } from '../lib.js'

const ACCEPT = '.pdf,.txt,.md,.markdown'

export default function Documents() {
  const documents = useResource(api.listDocuments)
  const [uploading, setUploading] = useState(false)
  const [messages, setMessages] = useState([])
  const [error, setError] = useState(null)
  const [preview, setPreview] = useState(null)
  const [dragging, setDragging] = useState(false)
  const inputRef = useRef(null)

  async function upload(files) {
    if (!files.length) return
    setUploading(true)
    setMessages([])
    const results = []
    for (const file of files) {
      try {
        const doc = await api.uploadDocument(file)
        results.push({ ok: true, text: `${file.name}: ${doc.char_count.toLocaleString()} characters extracted` })
      } catch (e) {
        results.push({ ok: false, text: `${file.name}: ${e.message}` })
      }
    }
    setMessages(results)
    setUploading(false)
    documents.reload()
  }

  async function remove(doc) {
    if (!window.confirm(`Delete "${doc.filename}"? It will also be removed from every index.`)) return
    try {
      await api.deleteDocument(doc.id)
      if (preview?.id === doc.id) setPreview(null)
      documents.reload()
    } catch (e) {
      setError(e)
    }
  }

  async function showPreview(doc) {
    try {
      setPreview(await api.getDocument(doc.id))
    } catch (e) {
      setError(e)
    }
  }

  return (
    <div className="space-y-6">
      <ErrorBanner error={error || documents.error} onClose={() => setError(null)} />

      <Card title="Upload documents">
        <div
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDragging(false)
            upload([...e.dataTransfer.files])
          }}
          onClick={() => inputRef.current?.click()}
          className={`cursor-pointer rounded-lg border-2 border-dashed px-6 py-10 text-center transition-colors ${
            dragging ? 'border-indigo-400 bg-indigo-50' : 'border-slate-300 hover:border-slate-400'
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            multiple
            accept={ACCEPT}
            className="hidden"
            onChange={(e) => {
              upload([...e.target.files])
              e.target.value = ''
            }}
          />
          {uploading ? (
            <span className="inline-flex items-center gap-2 text-sm text-slate-600">
              <Spinner /> Extracting text…
            </span>
          ) : (
            <>
              <p className="text-sm font-medium text-slate-700">Drop files here or click to browse</p>
              <p className="mt-1 text-xs text-slate-500">PDF, TXT or Markdown, up to 20 MB each</p>
            </>
          )}
        </div>
        {messages.length > 0 && (
          <ul className="mt-4 space-y-1 text-sm">
            {messages.map((m, i) => (
              <li key={i} className={m.ok ? 'text-emerald-700' : 'text-rose-700'}>
                {m.ok ? '✓' : '✕'} {m.text}
              </li>
            ))}
          </ul>
        )}
      </Card>

      <div className="grid gap-6 lg:grid-cols-5">
        <Card title={`Documents (${documents.data?.length ?? 0})`} className="lg:col-span-3">
          {documents.loading ? (
            <Spinner />
          ) : !documents.data?.length ? (
            <Empty>No documents yet. Upload some to get started.</Empty>
          ) : (
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-slate-500">
                <tr>
                  <th className="pb-2 font-medium">File</th>
                  <th className="pb-2 font-medium">Type</th>
                  <th className="pb-2 text-right font-medium">Size</th>
                  <th className="pb-2 text-right font-medium">Characters</th>
                  <th />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {documents.data.map((doc) => (
                  <tr key={doc.id} className={preview?.id === doc.id ? 'bg-indigo-50/50' : ''}>
                    <td className="py-2 font-medium text-slate-800">{doc.filename}</td>
                    <td className="py-2">
                      <Badge>{doc.file_type}</Badge>
                    </td>
                    <td className="py-2 text-right tabular-nums text-slate-600">{formatBytes(doc.size_bytes)}</td>
                    <td className="py-2 text-right tabular-nums text-slate-600">{doc.char_count.toLocaleString()}</td>
                    <td className="py-2 text-right whitespace-nowrap">
                      <Button size="sm" variant="ghost" onClick={() => showPreview(doc)}>
                        View
                      </Button>
                      <Button size="sm" variant="danger" onClick={() => remove(doc)}>
                        Delete
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>

        <Card title={preview ? `Extracted text · ${preview.filename}` : 'Extracted text'} className="lg:col-span-2">
          {preview ? (
            <pre className="max-h-[32rem] overflow-auto whitespace-pre-wrap font-sans text-sm leading-relaxed text-slate-700">
              {preview.text}
            </pre>
          ) : (
            <Empty>Select “View” to see the cleaned text that will be chunked.</Empty>
          )}
        </Card>
      </div>
    </div>
  )
}
