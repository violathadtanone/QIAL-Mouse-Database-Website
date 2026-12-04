import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { downloadCsv } from '../utils/csvExport'
import { DataError, Skeleton } from './DataStates'
import { getPublicTableConfig, publicTableConfigs, usePublicTablePage } from '../data/tableBrowser'
import { valueLabel } from '../data/researchCatalog'
import { ResultPagination } from './ResultPagination'

const PAGE_SIZE = 25

export function TableBrowser() {
  const [searchParams, setSearchParams] = useSearchParams()
  const requestedTable = searchParams.get('table')
  const table =
    publicTableConfigs.find(entry => entry.table === requestedTable)?.table ??
    'Animal'
  const [page, setPage] = useState(1)
  const [query, setQuery] = useState('')
  const spec = getPublicTableConfig(table)
  const result = usePublicTablePage(table, page, PAGE_SIZE, query)
  function changeTable(next: string) {
    setPage(1)
    setQuery('')
    setSearchParams(current => {
      const updated = new URLSearchParams(current)
      updated.set('view', 'tables')
      updated.set('table', next)
      return updated
    }, { replace: true })
  }
  return <section className="table-browser" aria-labelledby="browse-tables-heading">
    <div className="table-browser-heading"><div><span className="eyebrow">REVIEWED READ-ONLY ACCESS</span><h2 id="browse-tables-heading">Browse tables</h2><p>Explore bounded pages from reviewed public research tables. Large measurement collections are never loaded in full.</p></div><label className="table-picker">Table<select value={table} onChange={event => changeTable(event.target.value)}>{publicTableConfigs.map(entry => <option key={entry.table} value={entry.table} disabled={!entry.available}>{entry.label}{entry.available ? '' : ' · review pending'}</option>)}</select></label></div>
    <p className="table-browser-description">{spec.description} Source table: <code>{spec.table}</code></p>
    {!spec.available ? <div className="empty-state"><h3>Table access is not yet reviewed</h3><p>This table remains preserved in the database and is tracked for a future public column review.</p></div> : <><div className="table-browser-toolbar"><label>Filter first column<input type="search" value={query} placeholder={spec.columns[0]} onChange={event => { setQuery(event.target.value); setPage(1) }} /></label><span>{result.data ? `${result.data.count.toLocaleString('en-US')} matching rows` : 'Loading rows…'}</span><button className="button button-outline" disabled={!result.data?.rows.length} onClick={() => result.data && downloadCsv(result.data.rows, result.data.columns, `qial-${spec.table.toLowerCase().replaceAll(' ', '-')}-page-${page}.csv`)}>Export page CSV</button></div>{result.isPending ? <div className="table-loading" role="status"><Skeleton/><Skeleton/><Skeleton/></div> : result.isError ? <DataError message={result.error.message} onRetry={() => void result.refetch()} /> : <><div className="table-scroll" role="region" aria-label={`${spec.label} table`} tabIndex={0}><table className="research-table"><thead><tr>{result.data.columns.map(column => <th scope="col" key={column}>{column}</th>)}</tr></thead><tbody>{result.data.rows.length ? result.data.rows.map((row, index) => <tr key={`${spec.table}-${index}`}>{result.data.columns.map(column => <td key={column}>{valueLabel(row[column])}</td>)}</tr>) : <tr><td colSpan={result.data.columns.length}>No rows match this filter.</td></tr>}</tbody></table></div><ResultPagination total={result.data.count} page={page} size={PAGE_SIZE} label="Table result pages" onPageChange={setPage} /></>}</>}
  </section>
}
