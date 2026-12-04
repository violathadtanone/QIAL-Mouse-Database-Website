import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  animalMeasurements,
  measurementChildren,
  measurementTables,
  type MeasurementTable,
} from '../data/animalMeasurements'
import { valueLabel } from '../data/researchCatalog'
import { DataError } from './DataStates'
import { ResultPagination } from './ResultPagination'
import { downloadCsv } from '../utils/csvExport'

const PAGE_SIZE = 25
const measurementNames: Record<MeasurementTable, string> = {
  MWM: 'Morris Water Maze (MWM)',
  NOR: 'Novel Object Recognition (NOR)',
  FC: 'Fear Conditioning (FC)',
  Metadata: 'Regional Anatomical Measurements',
}
const measurementDescriptions: Record<MeasurementTable, string> = {
  MWM: 'Spatial learning and memory — how mice learn and remember the location of a hidden platform.',
  NOR: 'Recognition memory — how mice distinguish familiar objects from unfamiliar ones.',
  FC: 'Associative learning and memory — responses to previously learned cues or environments.',
  Metadata: 'Quantitative measurements of individual brain regions.',
}
const labels: Record<string, string> = {
  volume_mm3: 'Volume (mm³)',
  mouse_region: 'Region',
  roi: 'ROI',
  metadata_id: 'Measurement ID',
  NOR_id: 'NOR ID',
  FC_id: 'FC ID',
  MWM_id: 'MWM ID',
  pct_total_time_freezing: 'Total time freezing (%)',
  pct_component_time_freezing: 'Component time freezing (%)',
}

export function fieldLabel(key: string) {
  return labels[key] ?? key.replaceAll('_', ' ').replace(/^./, char => char.toUpperCase())
}

function ChildMeasurements({
  table,
  id,
}: {
  table: 'Metadata Chunks' | 'NOR Objects' | 'FC Component'
  id: string
}) {
  const query = useQuery({
    queryKey: ['measurement-children', table, id],
    queryFn: () => measurementChildren(table, id),
  })
  if (query.isPending) return <p role="status">Loading associated measurements…</p>
  if (query.isError) {
    return <DataError message={query.error.message} onRetry={() => void query.refetch()} />
  }
  const fields = Object.keys(query.data[0] ?? {}).filter(
    key => !['createdAt', 'updatedAt', 'animal_id'].includes(key),
  )
  return query.data.length ? (
    <div className="table-scroll" role="region" aria-label={`${table} details`} tabIndex={0}>
      <table className="research-table">
        <thead>
          <tr>{fields.map(field => <th scope="col" key={field}>{fieldLabel(field)}</th>)}</tr>
        </thead>
        <tbody>
          {query.data.map((row, index) => (
            <tr key={index}>{fields.map(field => <td key={field}>{valueLabel(row[field])}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <p>No associated {table.toLowerCase()} records are available.</p>
  )
}

function MeasurementRows({
  table,
  animalId,
}: {
  table: MeasurementTable
  animalId: string
}) {
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<string | null>(null)
  const query = useQuery({
    queryKey: ['measurements', animalId, table, page],
    queryFn: () => animalMeasurements(table, animalId, page),
  })
  const spec = measurementTables[table]
  if (query.isPending) return <p role="status">Loading {spec.title.toLowerCase()}…</p>
  if (query.isError) {
    return <DataError message={query.error.message} onRetry={() => void query.refetch()} />
  }

  const { rows, count } = query.data
  const childTable =
    table === 'Metadata' ? 'Metadata Chunks' :
      table === 'NOR' ? 'NOR Objects' :
        table === 'FC' ? 'FC Component' : null
  const childId = table === 'Metadata' ? 'metadata_id' : table === 'NOR' ? 'NOR_id' : 'component_id'
  const childLabel = table === 'Metadata' ? 'statistics' : table === 'NOR' ? 'objects' : 'component'

  return (
    <>
      <div className="measurement-toolbar">
        <p>{count.toLocaleString('en-US')} recorded observations</p>
        <button
          className="button button-outline measurement-action-button"
          disabled={!rows.length}
          onClick={() => downloadCsv(
            rows,
            ['animal_id', ...spec.fields],
            `qial-${animalId}-${table.toLowerCase()}-page-${page}.csv`,
          )}
        >
          Export this page (CSV)
        </button>
      </div>
      {rows.length ? (
        <>
          <div className="table-scroll" role="region" aria-label={`${spec.title} results`} tabIndex={0}>
            <table className="research-table">
              <thead>
                <tr>
                  {spec.fields.map(field => <th scope="col" key={field}>{fieldLabel(field)}</th>)}
                  {childTable && <th scope="col">Details</th>}
                </tr>
              </thead>
              <tbody>
                {rows.map((row, index) => (
                  <tr key={String(row[spec.order] ?? index)}>
                    {spec.fields.map(field => <td key={field}>{valueLabel(row[field])}</td>)}
                    {childTable && (
                      <td>
                        <button
                          className="button button-outline measurement-action-button"
                          onClick={() => setSelected(String(row[childId]))}
                        >
                          View {childLabel}
                          <span className="sr-only"> {String(row[childId])}</span>
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <ResultPagination
            total={count}
            page={page}
            size={PAGE_SIZE}
            label={`${spec.title} observations`}
            onPageChange={nextPage => {
              setPage(nextPage)
              setSelected(null)
            }}
          />
        </>
      ) : (
        <p>No {spec.title.toLowerCase()} are recorded for this animal.</p>
      )}
      {selected && childTable && (
        <div className="child-measurements">
          <h3>{childTable} · {selected}</h3>
          <ChildMeasurements key={selected} table={childTable} id={selected} />
        </div>
      )}
      <p className="small-copy">
        Units are shown where established by the schema; other measurement units are not inferred.
      </p>
    </>
  )
}

export function AnimalMeasurements({ animalId }: { animalId: string }) {
  const [open, setOpen] = useState<Set<string>>(new Set())
  return (
    <section className="animal-measurements">
      <h2>Associated research measurements</h2>
      <p>Open a section to retrieve this animal’s recorded observations in pages.</p>
      {(Object.keys(measurementTables) as MeasurementTable[]).map(table => (
        <details
          className="measurement-section"
          key={table}
          onToggle={event => {
            const expanded = event.currentTarget.open
            setOpen(previous => {
              const next = new Set(previous)
              if (expanded) next.add(table)
              else next.delete(table)
              return next
            })
          }}
        >
          <summary>
            <span>{measurementNames[table]}</span>
            <small>{measurementDescriptions[table]}</small>
          </summary>
          {open.has(table) && <MeasurementRows table={table} animalId={animalId} />}
        </details>
      ))}
      <p className="small-copy">
        Genotype is a recorded genetic category, not gene expression. Subject-level RNA-seq records are not currently available.
      </p>
    </section>
  )
}
