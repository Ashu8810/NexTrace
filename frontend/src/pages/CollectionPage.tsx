import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { API_BASE_URL } from '../api/client'
import { PageHeading } from '../components/Feedback'
import { useWorkspace } from '../hooks/useWorkspace'
import './collection.css'

interface Status { claude_configured: boolean; live_workspace: boolean; public_company_count: number }
interface Draft { token: string; url: string; collected_at: string; provider: string; facts: { field: string; value: string; quote: string }[] }

async function request<T>(path: string, body?: object, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${API_BASE_URL}/collection/${path}`, {
    method: body ? 'POST' : 'GET',
    headers: body ? { 'Content-Type': 'application/json', 'X-NexTrace-Import': '1' } : {},
    body: body ? JSON.stringify(body) : undefined,
    signal,
  })
  const data = await response.json()
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : `Request failed (${response.status})`)
  return data as T
}

export default function CollectionPage() {
  const { refresh } = useWorkspace()
  const [status, setStatus] = useState<Status | null>(null)
  const [url, setUrl] = useState('')
  const [provider, setProvider] = useState('metadata')
  const [draft, setDraft] = useState<Draft | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [company, setCompany] = useState<string | null>(null)
  const abort = useRef<AbortController | null>(null)
  useEffect(() => {
    const controller = new AbortController()
    request<Status>('status', undefined, controller.signal).then(setStatus).catch(e => {
      if (!controller.signal.aborted) setError(String(e.message))
    })
    return () => { controller.abort(); abort.current?.abort() }
  }, [])

  async function collect() {
    const controller = new AbortController()
    abort.current = controller
    setBusy(true); setError(''); setDraft(null); setCompany(null)
    try {
      setDraft(await request<Draft>('preview', { url, provider }, controller.signal))
    } catch (e) {
      if (!controller.signal.aborted) setError(e instanceof Error ? e.message : 'Collection failed')
    } finally { if (!controller.signal.aborted) setBusy(false) }
  }

  async function save() {
    if (!draft) return
    const controller = new AbortController()
    abort.current = controller
    setBusy(true); setError('')
    try {
      const result = await request<{ company_id: string }>('import', { token: draft.token }, controller.signal)
      setCompany(result.company_id); setDraft(null); refresh()
      setStatus(await request<Status>('status', undefined, controller.signal))
    } catch (e) {
      if (!controller.signal.aborted) setError(e instanceof Error ? e.message : 'Import failed')
    } finally { if (!controller.signal.aborted) setBusy(false) }
  }

  return <div className="collection-page">
    <PageHeading eyebrow="WORKSPACE / PUBLIC SOURCES" title="Collect company data"
      description="Build your company graph from public websites, with a source and supporting text for every imported fact." />
    <section className="collection-panel">
      <div className="collection-status">
        <strong>{status?.live_workspace ? 'Live workspace' : 'Workspace setup'}</strong>
        <span>{status ? `${status.public_company_count} public company accounts` : 'Checking connection…'}</span>
      </div>
      {status && !status.live_workspace && <p role="status">Imports require a separate live database. Follow docs/LIVE_DATA.md to configure it. You can still preview a website.</p>}
      <form onSubmit={event => { event.preventDefault(); void collect() }}>
        <label htmlFor="company-website">Official company website or About page</label>
        <input id="company-website" type="url" required placeholder="https://company.com/about" value={url} disabled={busy}
          onChange={event => { setUrl(event.target.value); setDraft(null); setCompany(null) }} />
        <label htmlFor="company-extractor">Extraction</label>
        <select id="company-extractor" value={provider} disabled={busy} onChange={event => { setProvider(event.target.value); setDraft(null) }}>
          <option value="metadata">Website metadata · no API key needed</option>
          <option value="claude" disabled={!status?.claude_configured}>Claude · {status?.claude_configured ? 'configured' : 'requires server API key and model'}</option>
        </select>
        <p className="muted">Metadata extracts the published company name and description. Claude can also extract explicitly stated industry, size and capabilities. Collection respects robots.txt; blocked or unreadable pages show an error.</p>
        <button type="submit" className="button primary" disabled={busy || !status}>{busy ? 'Working…' : 'Collect and preview'}</button>
      </form>
    </section>
    {error && <p className="collection-error" role="alert">{error}</p>}
    {company && <section className="collection-panel" role="status"><h2>Company imported</h2><p>The account and its evidence are ready to inspect.</p><Link className="button primary" to={`/accounts/${company}`}>Open account</Link> <Link className="button secondary" to={`/accounts/${company}?tab=graph`}>Explore graph</Link></section>}
    {draft && <section className="collection-panel">
      <h2>Review source claims</h2>
      <p><a href={draft.url} target="_blank" rel="noreferrer">{draft.url}</a></p>
      <p className="muted">Collected {new Date(draft.collected_at).toLocaleString()} · {draft.provider}. This is collection time, not the date a claim was first published.</p>
      <p>These are unverified website claims. Check that the page represents the intended business before importing. A published name does not establish a registered legal identity.</p>
      <div className="collection-facts">{draft.facts.map((fact, index) => <article key={index}>
        <span className="eyebrow">{fact.field.replace('_', ' ')}</span><p>{fact.value}</p><blockquote>{fact.quote}</blockquote>
      </article>)}</div>
      <button className="button primary" disabled={busy || !status?.live_workspace} onClick={() => void save()}>{busy ? 'Importing…' : 'Import reviewed facts'}</button>
    </section>}
    <section className="collection-panel"><h2>Connect the rest of the customer story</h2>
      <p>Public websites provide company claims. Real purchases, shipping addresses and first-party website events need your own commerce or CRM data. Those sections stay empty until you connect those sources.</p>
      <p>Imports retain source URLs, collection times, evidence text and changes. Reimporting the same website updates its account; it does not manufacture orders, buyer intent or verified relationships.</p>
    </section>
  </div>
}
