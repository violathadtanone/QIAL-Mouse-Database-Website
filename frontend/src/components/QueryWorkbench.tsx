import { useState } from 'react'
import { DataError, Skeleton } from './DataStates'
import { useWorkbenchDataset, type AnalysisRow, type WorkbenchQuery } from '../data/analysisData'
import { downloadCsv } from '../utils/csvExport'

function cellValue(value: unknown): string {
  if (value == null) return '—'
  if (Array.isArray(value)) return value.join(', ')
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

export function QueryWorkbench() {
  const result = useWorkbenchDataset()
  const [queryId, setQueryId] = useState('')
  const [search, setSearch] = useState('')
  const [minimumCount, setMinimumCount] = useState('0')
  const [applied, setApplied] = useState<{ search: string; minimumCount: number } | null>(null)
  const [hasRun, setHasRun] = useState(false)

  if (result.isPending) return <section className="query-workbench" role="status"><h2>Saved SQL workbench</h2><p>Loading approved query definitions…</p><Skeleton /></section>
  if (result.isError) return <section className="query-workbench"><h2>Saved SQL workbench</h2><DataError message={result.error.message} onRetry={() => void result.refetch()} /></section>
  const queries = result.data?.queries ?? []
  const selected: WorkbenchQuery | undefined = queries.find(query => query.id === queryId) ?? queries[0]
  const visibleRows = selected && applied
    ? selected.resultRows.filter(row => {
      const matchesText = !applied.search || JSON.stringify(row).toLowerCase().includes(applied.search)
      const value = row[selected.minimumCountField]
      const matchesCount = typeof value === 'number' && value >= applied.minimumCount
      return matchesText && matchesCount
    })
    : []
  const columns = visibleRows.length ? Object.keys(visibleRows[0]) : selected?.resultRows[0] ? Object.keys(selected.resultRows[0]) : []

  function chooseQuery(nextId: string) {
    setQueryId(nextId)
    setHasRun(false)
    setApplied(null)
  }

  function runSavedResult() {
    const parsedMinimum = Number(minimumCount)
    setApplied({
      search: search.trim().toLowerCase(),
      minimumCount: Number.isFinite(parsedMinimum) && parsedMinimum >= 0 ? parsedMinimum : 0,
    })
    setHasRun(true)
  }

  function exportRows() {
    if (!selected || !visibleRows.length) return
    downloadCsv(visibleRows, columns, `qial-${selected.id.replaceAll('_', '-')}-results.csv`)
  }

  if (!selected) return <section className="query-workbench"><h2>Saved SQL workbench</h2><p className="analysis-empty">No reviewed saved queries are available.</p></section>

  return (
    <section className="query-workbench" aria-labelledby="query-workbench-heading">
      <div className="query-workbench-heading">
        <div><span className="eyebrow">APPROVED READ-ONLY QUERIES</span><h2 id="query-workbench-heading">Saved SQL workbench</h2><p>Inspect a reviewed SQL template and retrieve its bounded precomputed result.</p></div>
        <label>Saved analysis<select value={selected.id} onChange={event => chooseQuery(event.target.value)}>{queries.map(query => <option value={query.id} key={query.id}>{query.title}</option>)}</select></label>
      </div>
      <div className="query-execution-note"><strong>Execution mode:</strong> {result.data?.executionMode} {result.data?.parameterNote}</div>
      <details className="query-template">
        <summary>Inspect SQL template</summary>
        <pre><code>{selected.sql}</code></pre>
      </details>
      <div className="query-parameters">
        <label>{selected.searchParameter.name}<input type="search" value={search} onChange={event => setSearch(event.target.value)} placeholder="Search result fields" /></label>
        <label>{selected.minimumCountParameter.name}<input type="number" min="0" step="1" value={minimumCount} onChange={event => setMinimumCount(event.target.value)} /></label>
        <button className="button button-primary" onClick={runSavedResult}>Retrieve saved result</button>
        <button className="button button-outline" disabled={!hasRun || !visibleRows.length} onClick={exportRows}>Export result CSV</button>
      </div>
      {hasRun ? <>
        <div className="query-results-heading">
          <h3>{visibleRows.length.toLocaleString('en-US')} matching rows</h3>
          <span>{selected.resultRows.length.toLocaleString('en-US')} bounded rows available · {selected.resultRowCount.toLocaleString('en-US')} saved query rows</span>
        </div>
        {selected.resultTruncated && <p className="analysis-caution">The browser result is capped at 1,000 rows. The saved SQL template and result count are shown above; this interface does not run additional live SQL.</p>}
        {!visibleRows.length ? <div className="empty-state"><h3>No saved rows match</h3><p>Adjust the text search or minimum-count threshold and retrieve again.</p></div> : <div className="table-scroll" role="region" aria-label={`${selected.title} query results`} tabIndex={0}><table className="research-table"><thead><tr>{columns.map(column => <th scope="col" key={column}>{column}</th>)}</tr></thead><tbody>{visibleRows.map((row: AnalysisRow, index) => <tr key={`${selected.id}-${index}`}>{columns.map(column => <td key={column}>{cellValue(row[column])}</td>)}</tr>)}</tbody></table></div>}
      </> : <div className="empty-state"><h3>Ready to retrieve a saved result</h3><p>Optional parameters filter the bounded result rows; they are not interpolated into SQL.</p></div>}
    </section>
  )
}
