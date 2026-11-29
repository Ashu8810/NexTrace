import { useState } from 'react'

export function MultiChoice({ title, choices, selected, choose, emptyLabel = 'All available', clearLabel = 'Use all / clear selection' }: { emptyLabel?: string; clearLabel?: string; title: string; choices: Array<{ id: string; label: string }>; selected: string[]; choose: (ids: string[]) => void }) {
  const [query, setQuery] = useState('')
  return <details className="need-multi"><summary>{title} · {selected.length ? `${selected.length} selected` : emptyLabel}</summary><div className="need-multi-body"><input type="search" aria-label={`Search ${title.toLowerCase()}`} value={query} placeholder={`Filter ${title.toLowerCase()}…`} onChange={e => setQuery(e.target.value)}/><button type="button" onClick={() => choose([])}>{clearLabel}</button><div className="need-check-list">{choices.filter(c => c.label.toLowerCase().includes(query.toLowerCase())).map(c => <label key={c.id}><input type="checkbox" aria-label={`Select ${title.toLowerCase()} ${c.label}`} checked={selected.includes(c.id)} onChange={() => choose(selected.includes(c.id) ? selected.filter(id => id !== c.id) : [...selected, c.id])}/>{c.label}</label>)}</div></div></details>
}

