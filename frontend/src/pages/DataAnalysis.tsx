import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { DataError, Skeleton } from '../components/DataStates'
import {
  useAnalysisSummary,
  useGraphDataset,
  type AnalysisRow,
  type GraphDataset,
} from '../data/analysisData'
import { downloadCsv } from '../utils/csvExport'
import { PageHeaderIllustration } from '../components/PageHeaderIllustration'

interface BarDatum {
  label: string
  value: number
  hint?: string
}

const chartPalette = ['#202C70', '#4338A8', '#3478F6', '#00B9F2', '#23D9A0', '#F9D849', '#F65DB3']

function colorForLabel(label: string): string {
  const normalized = label.toLowerCase()
  if (/\bfemale\b|\bf\b/.test(normalized)) return '#F65DB3'
  if (/\bmale\b|\bm\b/.test(normalized)) return '#3478F6'
  if (normalized.includes('control')) return '#23D9A0'
  if (normalized.includes('hfd')) return '#F9D849'
  if (normalized.includes('segmentation') || normalized.includes('label')) return '#F65DB3'
  if (normalized.includes('mri')) return '#3478F6'
  if (/\bct\b/.test(normalized)) return '#00B9F2'
  const hash = [...normalized].reduce((sum, character) => sum + character.charCodeAt(0), 0)
  return chartPalette[hash % chartPalette.length]
}

function labelOf(value: unknown): string {
  return value == null || value === '' ? 'Not recorded' : String(value)
}

function numberOf(row: AnalysisRow, key: string): number | null {
  const value = row[key]
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}

function formatted(value: number): string {
  return value.toLocaleString('en-US', { maximumFractionDigits: 2 })
}

function BarChart({ data, emptyMessage = 'No measurements available.' }: { data: BarDatum[]; emptyMessage?: string }) {
  if (!data.length) return <p className="analysis-empty">{emptyMessage}</p>
  const maximum = Math.max(1, ...data.map(item => item.value))
  return (
    <div className="analysis-bars">
      {data.map(item => (
        <div className="analysis-bar-row" key={item.label}>
          <span className="analysis-bar-label" title={item.label}>{item.label}</span>
          <span className="analysis-bar-track" aria-hidden="true">
            <span className="analysis-bar-fill" style={{ width: `${Math.max(1, (item.value / maximum) * 100)}%`, background: colorForLabel(item.label) }} />
          </span>
          <strong>{formatted(item.value)}</strong>
          {item.hint && <small>{item.hint}</small>}
        </div>
      ))}
    </div>
  )
}

function distinctValues(rows: AnalysisRow[], key: string): string[] {
  return [...new Set(rows.map(row => labelOf(row[key])))].sort((a, b) => a.localeCompare(b))
}

interface PlotPoint {
  x: number
  y: number
  label: string
  color?: string
}

function ScatterPlot({ points, xLabel, yLabel, accessibleLabel }: {
  points: PlotPoint[]
  xLabel: string
  yLabel: string
  accessibleLabel: string
}) {
  if (!points.length) return <p className="analysis-empty">No complete numeric pairs are available for this selection.</p>
  const width = 640
  const height = 330
  const left = 54
  const right = 18
  const top = 18
  const bottom = 48
  const xMin = Math.min(...points.map(point => point.x))
  const xMax = Math.max(...points.map(point => point.x))
  const yMin = Math.min(...points.map(point => point.y))
  const yMax = Math.max(...points.map(point => point.y))
  const xRange = xMax - xMin || 1
  const yRange = yMax - yMin || 1
  const x = (value: number) => left + ((value - xMin) / xRange) * (width - left - right)
  const y = (value: number) => top + (1 - (value - yMin) / yRange) * (height - top - bottom)
  const xTicks = Array.from({ length: 5 }, (_, index) => xMin + (xRange * index) / 4)
  const yTicks = Array.from({ length: 5 }, (_, index) => yMin + (yRange * index) / 4)
  return (
    <svg className="analysis-scatter" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={accessibleLabel}>
      {xTicks.map((tick, index) => (
        <g className="analysis-scatter-tick" key={`x-${index}`}>
          <line x1={x(tick)} y1={top} x2={x(tick)} y2={height - bottom} />
          <text x={x(tick)} y={height - bottom + 17} textAnchor="middle">{formatted(tick)}</text>
        </g>
      ))}
      {yTicks.map((tick, index) => (
        <g className="analysis-scatter-tick" key={`y-${index}`}>
          <line x1={left} y1={y(tick)} x2={width - right} y2={y(tick)} />
          <text x={left - 8} y={y(tick) + 4} textAnchor="end">{formatted(tick)}</text>
        </g>
      ))}
      <line x1={left} y1={height - bottom} x2={width - right} y2={height - bottom} />
      <line x1={left} y1={top} x2={left} y2={height - bottom} />
      {points.map((point, index) => (
        <circle key={`${point.label}-${index}`} cx={x(point.x)} cy={y(point.y)} r="3.5" fill={point.color ?? '#3478f6'} fillOpacity="0.68">
          <title>{`${point.label}: ${xLabel} ${formatted(point.x)}, ${yLabel} ${formatted(point.y)}`}</title>
        </circle>
      ))}
      <text x={(left + width - right) / 2} y={height - 10} textAnchor="middle">{xLabel}</text>
      <text transform={`translate(14 ${(top + height - bottom) / 2}) rotate(-90)`} textAnchor="middle">{yLabel}</text>
    </svg>
  )
}

function BehaviorAnalysis({ charts }: { charts: Record<string, AnalysisRow[]> }) {
  const [behavior, setBehavior] = useState('mwm')
  const [groupFilter, setGroupFilter] = useState('')
  const definitions = [
    { id: 'mwm', label: 'Morris water maze', chart: 'mwm_by_stage_test_trial', filterKey: 'stage', filterLabel: 'Stage', valueKey: 'mean_distance', valueLabel: 'Mean recorded distance (unit unspecified)' },
    { id: 'nor', label: 'Novel object recognition', chart: 'nor_by_stage_trial', filterKey: 'stage', filterLabel: 'Stage', valueKey: 'mean_recognition_index', valueLabel: 'Mean recognition index (scale unspecified)' },
    { id: 'fc', label: 'Fear conditioning', chart: 'fc_by_component_trial', filterKey: 'experiment', filterLabel: 'Experiment', valueKey: 'mean_pct_total_time_freezing', valueLabel: 'Mean total-time freezing (%)' },
  ]
  const selected = definitions.find(item => item.id === behavior) ?? definitions[0]
  const rows = charts[selected.chart] ?? []
  const filters = distinctValues(rows, selected.filterKey)
  const selectedFilter = filters.includes(groupFilter) ? groupFilter : ''
  const visibleRows = rows
    .filter(row => !selectedFilter || labelOf(row[selected.filterKey]) === selectedFilter)
    .flatMap(row => {
      const group = selected.id === 'mwm'
        ? `${labelOf(row.stage)} · test ${labelOf(row.test)} · trial ${labelOf(row.trial)}`
        : selected.id === 'nor'
          ? `${labelOf(row.stage)} · trial ${labelOf(row.trial)} · ${labelOf(row.treatment)}`
          : `${labelOf(row.experiment)} · component ${labelOf(row.component_id).slice(0, 8)} · trial ${labelOf(row.trial)}`
      const value = numberOf(row, selected.valueKey)
      const animals = numberOf(row, 'animal_count')
      const observations = numberOf(row, 'observation_count')
      return value == null ? [] : [{
        label: group,
        value,
        hint: `${formatted(animals ?? 0)} animals · ${formatted(observations ?? 0)} observations`,
      }]
    })
    .slice(0, 12)
  return (
    <section className="analysis-panel" aria-labelledby="behavior-heading">
      <div className="analysis-panel-heading">
        <div><span className="eyebrow">REPEATED OBSERVATIONS</span><h2 id="behavior-heading">Behavioral measurements</h2></div>
        <div className="analysis-controls compact-controls">
          <label>Research table<select value={behavior} onChange={event => { setBehavior(event.target.value); setGroupFilter('') }}>
            {definitions.map(item => <option value={item.id} key={item.id}>{item.label}</option>)}
          </select></label>
          <label>{selected.filterLabel}<select value={selectedFilter} onChange={event => setGroupFilter(event.target.value)}>
            <option value="">All recorded groups</option>{filters.map(value => <option key={value} value={value}>{value}</option>)}
          </select></label>
        </div>
      </div>
      <p className="analysis-caption">{selected.valueLabel}. Stage, test, trial, treatment or component groupings are preserved; bars show up to 12 recorded groups.</p>
      <BarChart data={visibleRows} />
    </section>
  )
}

function PCAChart({ pca }: { pca: AnalysisRow & {
  available?: boolean
  scores?: AnalysisRow[]
  explainedVarianceRatio?: number[]
  limitations?: string[]
  animalCount?: number
  featureCount?: number
  anatomicalType?: string
  observationUnit?: string
  duplicateMeasurementRowsAveraged?: number
  imputation?: string
  standardization?: string
} }) {
  const scores = pca.scores ?? []
  const variance = pca.explainedVarianceRatio ?? []
  const pc1Variance = (variance[0] ?? 0) * 100
  const pc2Variance = (variance[1] ?? 0) * 100
  const combinedVariance = pc1Variance + pc2Variance
  const animalCount = pca.animalCount ?? scores.length
  const featureCount = pca.featureCount ?? 0
  const genotypes = [...new Set(scores.map(row => labelOf(row.genotype)))].sort()
  const colorByGenotype = new Map(genotypes.map((genotype, index) => [
    genotype,
    chartPalette[index % chartPalette.length],
  ]))
  const points = scores.flatMap(row => {
    const x = numberOf(row, 'pc1')
    const y = numberOf(row, 'pc2')
    if (x == null || y == null) return []
    const genotype = labelOf(row.genotype)
    return [{ x, y, label: `${labelOf(row.animal_id)} · ${genotype}`, color: colorByGenotype.get(genotype) }]
  })
  const plotGroups = new Map<string, AnalysisRow[]>()
  for (const row of scores) {
    const genotype = labelOf(row.genotype)
    plotGroups.set(genotype, [...(plotGroups.get(genotype) ?? []), row])
  }
  const broadGroups = [...plotGroups.entries()].filter(([, rows]) => rows.length >= 10)
  const pcaPattern = broadGroups.length >= 3
    ? 'The larger APOE22, APOE33, APOE44 and APOE44HN groups have broad, overlapping score ranges. APOE33 has a higher median PC2 score than APOE22 and APOE44 in this projection; these are descriptive patterns, not evidence of statistically distinct groups.'
    : 'Scores show the recorded animals in this sample only. Group differences are descriptive and have not been tested for statistical significance.'
  return (
    <section className="analysis-panel pca-analysis-panel" aria-labelledby="pca-heading">
      <div className="analysis-panel-heading"><div><span className="eyebrow">EXPLORATORY · UNSUPERVISED</span><h2 id="pca-heading">Machine Learning — Principal Component Analysis</h2></div></div>
      {pca.available ? <>
        <p className="pca-explanation">Principal Component Analysis (PCA) combines many anatomical measurements into a smaller number of summary dimensions, making it easier to explore similarities and differences between mice.</p>
        <div className="pca-metrics" aria-label="Principal component analysis results">
          <div><span>Animals included</span><strong>{formatted(animalCount)}</strong></div>
          <div><span>Input features</span><strong>{formatted(featureCount)}</strong></div>
          <div><span>PC1 variance</span><strong>{formatted(pc1Variance)}%</strong></div>
          <div><span>PC2 variance</span><strong>{formatted(pc2Variance)}%</strong></div>
          <div><span>Combined variance</span><strong>{formatted(combinedVariance)}%</strong></div>
        </div>
        <div className="pca-exploration-layout">
          <div className="pca-chart-column">
            <h3 className="pca-plot-title">Patterns of Regional Brain Anatomy Across Mouse Genotypes</h3>
            <div className="pca-chart-frame">
              <ScatterPlot
                points={points}
                xLabel={`PC1 (${formatted(pc1Variance)}%)`}
                yLabel={`PC2 (${formatted(pc2Variance)}%)`}
                accessibleLabel="Exploratory principal component scores, colored by recorded genotype"
              />
              <div className="analysis-legend pca-legend" role="group" aria-label="Recorded genotype color key">
                {genotypes.map(genotype => <span key={genotype}><i style={{ backgroundColor: colorByGenotype.get(genotype) }} />{genotype}</span>)}
              </div>
            </div>
          </div>
          <aside className="pca-interpretation" aria-label="How to interpret this PCA plot">
            <section>
              <h3>What are we exploring?</h3>
              <p>Whether regional brain anatomy exhibits different patterns across recorded mouse genotypes.</p>
            </section>
            <section>
              <h3>How to read the graph</h3>
              <p>Each point represents one mouse. Nearby points have more similar anatomical patterns in the displayed principal components.</p>
            </section>
            <section>
              <h3>What does it show?</h3>
              <p>{pcaPattern}</p>
            </section>
            <p className="analysis-caution">Genotype is shown for interpretation only and was not used to fit the PCA. The first two components capture {formatted(combinedVariance)}% of measured variation.</p>
          </aside>
        </div>
      </> : <p className="analysis-empty">{String(pca.reason ?? 'The current dataset does not support PCA.')}</p>}
    </section>
  )
}

function GraphMaker({ dataset }: { dataset: GraphDataset }) {
  const [plot, setPlot] = useState<'bar' | 'distribution' | 'scatter'>('bar')
  const [xKey, setXKey] = useState('genotype_display')
  const [yKey, setYKey] = useState(dataset.numericVariables[0]?.key ?? '')
  const [statistic, setStatistic] = useState<'count' | 'mean'>('count')
  const [filters, setFilters] = useState<Record<string, string>>({})
  const numericKeys = useMemo(() => new Set(dataset.numericVariables.map(item => item.key)), [dataset.numericVariables])
  const studyNames = useMemo(() => [...new Set(dataset.rows.flatMap(row => row.recorded_study_memberships ?? []))].sort(), [dataset.rows])
  const filteredRows = useMemo(() => dataset.rows.filter(row => {
    const categoryMatch = dataset.categories.every(category => !filters[category.key] || labelOf(row[category.key]) === filters[category.key])
    const studyMatch = !filters.study || (row.recorded_study_memberships ?? []).includes(filters.study)
    return categoryMatch && studyMatch
  }), [dataset, filters])
  const barData = useMemo(() => {
    const groups = new Map<string, { sum: number; count: number }>()
    for (const row of filteredRows) {
      const label = labelOf(row[xKey])
      const measure = statistic === 'mean' ? numberOf(row, yKey) : 1
      if (measure == null) continue
      const current = groups.get(label) ?? { sum: 0, count: 0 }
      current.sum += measure
      current.count += 1
      groups.set(label, current)
    }
    return [...groups.entries()]
      .map(([label, group]) => ({
        label,
        value: statistic === 'mean' ? group.sum / group.count : group.count,
        hint: statistic === 'mean' ? `${group.count} animals with recorded values` : `${group.count} animals`,
      }))
      .sort((a, b) => b.value - a.value)
      .slice(0, 12)
  }, [filteredRows, statistic, xKey, yKey])
  const distribution = useMemo(() => {
    const values = filteredRows.map(row => numberOf(row, xKey)).filter((value): value is number => value != null)
    if (!values.length) return []
    const minimum = Math.min(...values)
    const maximum = Math.max(...values)
    if (minimum === maximum) return [{ label: formatted(minimum), value: values.length }]
    const binCount = Math.min(10, Math.max(1, new Set(values).size))
    const width = (maximum - minimum) / binCount
    const bins = Array.from({ length: binCount }, (_, index) => ({
      label: `${formatted(minimum + index * width)}–${formatted(index === binCount - 1 ? maximum : minimum + (index + 1) * width)}`,
      value: 0,
    }))
    for (const value of values) {
      const index = Math.min(binCount - 1, Math.floor((value - minimum) / width))
      bins[index].value += 1
    }
    return bins
  }, [filteredRows, xKey])
  const scatterPoints = useMemo(() => filteredRows.flatMap(row => {
    const x = numberOf(row, xKey)
    const y = numberOf(row, yKey)
    return x == null || y == null ? [] : [{ x, y, label: row.animal_id }]
  }), [filteredRows, xKey, yKey])
  const xLabel = [...dataset.categories, ...dataset.numericVariables].find(item => item.key === xKey)?.label ?? xKey
  const yLabel = dataset.numericVariables.find(item => item.key === yKey)?.label ?? yKey
  const categoryOptions = useMemo(() => dataset.categories.map(category => ({
    key: category.key,
    values: distinctValues(dataset.rows, category.key),
  })), [dataset])

  function exportRows() {
    const columns = [
      'animal_id',
      ...dataset.categories.map(category => category.key),
      'recorded_study_memberships',
      ...dataset.numericVariables.map(item => item.key),
    ]
    const rows = filteredRows.map(row => ({
      ...row,
      recorded_study_memberships: (row.recorded_study_memberships ?? []).join('; '),
    }))
    downloadCsv(rows, columns, 'qial-filtered-graph-data.csv')
  }

  return (
    <section className="analysis-panel graph-maker" aria-labelledby="graph-maker-heading">
      <div className="analysis-panel-heading"><div><span className="eyebrow">USER-CONFIGURABLE</span><h2 id="graph-maker-heading">Graph Maker</h2><p>Build a simple plot from the one-row-per-animal analytical dataset.</p></div><button className="button button-outline" disabled={!filteredRows.length || filteredRows.length > 5000} onClick={exportRows}>Export filtered CSV ({filteredRows.length.toLocaleString('en-US')})</button></div>
      <div className="analysis-controls graph-controls">
        <label>Plot type<select value={plot} onChange={event => setPlot(event.target.value as typeof plot)}><option value="bar">Bar</option><option value="distribution">Distribution</option><option value="scatter">Scatter</option></select></label>
        <label>X variable<select value={xKey} onChange={event => setXKey(event.target.value)}>{dataset.categories.map(item => <option value={item.key} key={item.key}>{item.label}</option>)}{dataset.numericVariables.map(item => <option value={item.key} key={item.key}>{item.label} ({item.unit})</option>)}</select></label>
        {plot === 'bar' && <label>Bar value<select value={statistic} onChange={event => setStatistic(event.target.value as typeof statistic)}><option value="count">Animal count</option><option value="mean">Mean numeric variable</option></select></label>}
        {(plot === 'scatter' || (plot === 'bar' && statistic === 'mean')) && <label>Y variable<select value={yKey} onChange={event => setYKey(event.target.value)}>{dataset.numericVariables.map(item => <option value={item.key} key={item.key}>{item.label} ({item.unit})</option>)}</select></label>}
        {plot === 'scatter' && <span className="analysis-control-note">X and Y must both be numeric.</span>}
      </div>
      <div className="analysis-filter-grid">
        {categoryOptions.map(category => {
          const label = dataset.categories.find(item => item.key === category.key)?.label ?? category.key
          return <label key={category.key}>{label}<select value={filters[category.key] ?? ''} onChange={event => setFilters(current => ({ ...current, [category.key]: event.target.value }))}><option value="">All recorded values</option>{category.values.map(value => <option value={value} key={value}>{value}</option>)}</select></label>
        })}
        <label>Recorded study membership<select value={filters.study ?? ''} onChange={event => setFilters(current => ({ ...current, study: event.target.value }))}><option value="">All memberships</option>{studyNames.map(name => <option value={name} key={name}>{name}</option>)}</select></label>
      </div>
      <p className="analysis-caption">{filteredRows.length.toLocaleString('en-US')} animals match these filters. {dataset.observationUnit}; membership labels are recorded metadata, not diagnoses.</p>
      <div className="graph-output">
        {plot === 'bar' && <><p className="analysis-axis-caption">{statistic === 'mean' ? `Mean ${yLabel}` : 'Distinct animals'} by {xLabel}</p><BarChart data={barData} /></>}
        {plot === 'distribution' && (numericKeys.has(xKey)
          ? <><p className="analysis-axis-caption">Animal count by {xLabel} bin</p><BarChart data={distribution} /></>
          : <p className="analysis-empty">Choose a numerical X variable to draw a distribution.</p>)}
        {plot === 'scatter' && (numericKeys.has(xKey) && numericKeys.has(yKey)
          ? <ScatterPlot points={scatterPoints} xLabel={xLabel} yLabel={yLabel} accessibleLabel={`Animal scatter plot: ${xLabel} versus ${yLabel}`} />
          : <p className="analysis-empty">Choose numerical X and Y variables to draw a scatter plot.</p>)}
      </div>
      <p className="analysis-caution">{dataset.limitations.join(' ')}</p>
    </section>
  )
}

function AnalysisDashboard() {
  const summaryQuery = useAnalysisSummary()
  const graphQuery = useGraphDataset()
  const [selectedAnatomyType, setSelectedAnatomyType] = useState('')
  const [selectedAnatomyRegion, setSelectedAnatomyRegion] = useState('')
  if (summaryQuery.isPending || graphQuery.isPending) return <section className="section container" role="status"><h1>Data Visualization</h1><p>Loading generated research summaries…</p><Skeleton /></section>
  if (summaryQuery.isError) return <section className="section container"><h1>Data Visualization</h1><DataError message={summaryQuery.error.message} onRetry={() => void summaryQuery.refetch()} /></section>
  if (graphQuery.isError) return <section className="section container"><h1>Data Visualization</h1><DataError message={graphQuery.error.message} onRetry={() => void graphQuery.refetch()} /></section>

  const summary = summaryQuery.data
  const graph = graphQuery.data
  if (!summary || !graph) return null
  const genotypeCounts = new Map<string, number>()
  for (const row of summary.charts.animal_characteristics ?? []) {
    const genotype = labelOf(row.genotype)
    genotypeCounts.set(genotype, (genotypeCounts.get(genotype) ?? 0) + (numberOf(row, 'animal_count') ?? 0))
  }
  const genotypeBars = [...genotypeCounts.entries()].map(([label, value]) => ({ label, value })).sort((a, b) => b.value - a.value).slice(0, 10)
  const sexDietBars = (summary.charts.sex_diet_distribution ?? []).map(row => ({
    label: `${labelOf(row.sex)} · ${labelOf(row.diet)}`,
    value: numberOf(row, 'animal_count') ?? 0,
  })).sort((a, b) => b.value - a.value).slice(0, 10)
  const differentialExpressionBars = (summary.charts.differential_expression_comparisons ?? []).map(row => ({
    label: labelOf(row.comparison),
    value: numberOf(row, 'rows_adjusted_p_below_0_05') ?? 0,
    hint: `${formatted(numberOf(row, 'gene_rows') ?? 0)} gene rows · ${formatted(numberOf(row, 'distinct_genes') ?? 0)} distinct genes`,
  }))
  const membershipBars = (summary.charts.study_memberships ?? []).map(row => ({
    label: labelOf(row.study_name),
    value: numberOf(row, 'animal_count') ?? 0,
    hint: `${formatted(numberOf(row, 'orphan_membership_row_count') ?? 0)} orphan link rows`,
  }))
  const imagingCoverage = (summary.charts.imaging_coverage_by_genotype ?? []).map(row => ({
    label: `${labelOf(row.genotype)} (${formatted(numberOf(row, 'animals_with_mri_acquisitions') ?? 0)}/${formatted(numberOf(row, 'animal_count') ?? 0)})`,
    value: numberOf(row, 'animals_with_mri_acquisitions') ?? 0,
  })).sort((a, b) => b.value - a.value).slice(0, 10)
  const imagingTypes = (summary.charts.imaging_types ?? []).map(row => ({
    label: `${labelOf(row.record_role)} · ${labelOf(row.image_label)}`,
    value: numberOf(row, 'image_record_count') ?? 0,
    hint: `${formatted(numberOf(row, 'animal_count') ?? 0)} animals`,
  })).sort((a, b) => b.value - a.value)
  const qualityBars = summary.quality.missing_values
    .filter(row => (numberOf(row, 'missing_count') ?? 0) > 0 || (numberOf(row, 'invalid_record_count') ?? 0) > 0)
    .map(row => ({
      label: `${labelOf(row.table_name)}.${labelOf(row.column_name)}`,
      value: (numberOf(row, 'missing_count') ?? 0) + (numberOf(row, 'invalid_record_count') ?? 0),
      hint: `${formatted(numberOf(row, 'missing_count') ?? 0)} missing · ${formatted(numberOf(row, 'invalid_record_count') ?? 0)} invalid`,
    }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 10)
  const anatomyRows = summary.charts.regional_anatomy ?? []
  const anatomyTypes = distinctValues(anatomyRows, 'type')
  const anatomyRegions = distinctValues(anatomyRows, 'mouse_region')
  const anatomyType = anatomyTypes.includes(selectedAnatomyType) ? selectedAnatomyType : anatomyTypes[0]
  const anatomyRegion = anatomyRegions.includes(selectedAnatomyRegion) ? selectedAnatomyRegion : anatomyRegions[0]
  const selectedAnatomy = anatomyRows.filter(row => labelOf(row.type) === anatomyType && labelOf(row.mouse_region) === anatomyRegion)
  const anatomyBars = selectedAnatomy.map(row => ({
    label: `${labelOf(row.abbreviation)} · ${labelOf(row.hemisphere)}`,
    value: numberOf(row, 'mean_volume_mm3') ?? 0,
    hint: `${formatted(numberOf(row, 'animal_count') ?? 0)} animals · ${formatted(numberOf(row, 'measurement_count') ?? 0)} measurements`,
  }))
  const orphanRows = summary.quality.relationship_integrity.filter(row => (numberOf(row, 'orphan_rows') ?? 0) > 0)
  const duplicateRows = summary.quality.duplicate_references.filter(row => (numberOf(row, 'duplicate_rows') ?? 0) > 0)
  const generatedAt = new Date(summary.generatedAt)

  return (
    <div className="analysis-page">
      <section className="analysis-intro container research-page-header">
        <span className="eyebrow">QIAL-DB · RESEARCH DATA</span>
        <h1>Data Visualization</h1>
        <p>Explore summaries of available research records. Charts describe recorded observations; they do not establish clinical or causal conclusions.</p>
        <div className="analysis-intro-meta"><span>Analysis last updated: {Number.isNaN(generatedAt.getTime()) ? summary.generatedAt : generatedAt.toLocaleString()}</span><Link className="text-link" to="/database">Open Database Explorer →</Link></div>
        <PageHeaderIllustration variant="analysis" />
      </section>
      <section className="container analysis-content">
        <div className="analysis-stat-grid" aria-label="Research data summary">
          <div><span>Animal records</span><strong>{(summary.population.animal_records ?? 0).toLocaleString('en-US')}</strong><small>distinct Animal IDs</small></div>
          <div><span>Image records</span><strong>{(summary.population.image_records ?? 0).toLocaleString('en-US')}</strong><small>associations use Image.animal_id</small></div>
          <div><span>Animals with MRI acquisitions</span><strong>{(summary.population.animals_with_mri_acquisitions ?? 0).toLocaleString('en-US')}</strong><small>segmentation records excluded</small></div>
          <div><span>Recorded study memberships</span><strong>{(summary.population.study_membership_rows ?? 0).toLocaleString('en-US')}</strong><small>not disease diagnoses</small></div>
        </div>
        <div className="analysis-grid">
          <PCAChart pca={summary.pca} />
          <section className="analysis-panel" aria-labelledby="genotype-heading">
            <div className="analysis-panel-heading"><div><span className="eyebrow">POPULATION</span><h2 id="genotype-heading">Genotype distribution</h2></div></div>
            <p className="analysis-caption">Distinct animals by recorded genotype; all categories, including unrecorded or invalid values, remain in the denominator.</p>
            <BarChart data={genotypeBars} />
          </section>
          <section className="analysis-panel" aria-labelledby="sex-diet-heading">
            <div className="analysis-panel-heading"><div><span className="eyebrow">POPULATION</span><h2 id="sex-diet-heading">Sex and diet</h2></div></div>
            <p className="analysis-caption">Distinct animals by recorded sex/diet combination.</p>
            <BarChart data={sexDietBars} />
          </section>
          <section className="analysis-panel" aria-labelledby="deg-heading">
            <div className="analysis-panel-heading"><div><span className="eyebrow">GROUP-LEVEL RESULTS</span><h2 id="deg-heading">Differential-expression comparisons</h2></div></div>
            <p className="analysis-caption">Gene rows with adjusted p-value below 0.05 within each recorded comparison.</p>
            <BarChart data={differentialExpressionBars} />
            <p className="analysis-caution">These are group-comparison results, not individual-animal gene-expression measurements; they do not establish causal or diagnostic findings.</p>
          </section>
          <section className="analysis-panel" aria-labelledby="membership-heading">
            <div className="analysis-panel-heading"><div><span className="eyebrow">RECORDED MEMBERSHIPS</span><h2 id="membership-heading">Study cohorts</h2></div></div>
            <p className="analysis-caption">Known-animal counts come from AnimalStudiesJoin; orphan links are reported separately and membership is not a diagnosis.</p>
            <BarChart data={membershipBars} />
          </section>
          <section className="analysis-panel" aria-labelledby="coverage-heading">
            <div className="analysis-panel-heading"><div><span className="eyebrow">IMAGING COVERAGE</span><h2 id="coverage-heading">MRI acquisitions by genotype</h2></div></div>
            <p className="analysis-caption">Labels show animals with MRI acquisitions / all animals in that recorded genotype.</p>
            <BarChart data={imagingCoverage} />
          </section>
          <section className="analysis-panel" aria-labelledby="image-types-heading">
            <div className="analysis-panel-heading"><div><span className="eyebrow">IMAGE RECORDS</span><h2 id="image-types-heading">Types and availability</h2></div></div>
            <p className="analysis-caption">Derived segmentation is identified separately and is not counted as an independent MRI acquisition.</p>
            <BarChart data={imagingTypes} />
          </section>
          <BehaviorAnalysis charts={summary.charts} />
          <section className="analysis-panel" aria-labelledby="anatomy-heading">
            <div className="analysis-panel-heading"><div><span className="eyebrow">REGIONAL MEASUREMENTS</span><h2 id="anatomy-heading">Anatomical volumes</h2></div></div>
            <div className="analysis-controls compact-controls">
              <label>Recorded type<select value={anatomyType ?? ''} onChange={event => setSelectedAnatomyType(event.target.value)}>{anatomyTypes.map(value => <option value={value} key={value}>{value}</option>)}</select></label>
              <label>Region<select value={anatomyRegion ?? ''} onChange={event => setSelectedAnatomyRegion(event.target.value)}>{anatomyRegions.map(value => <option value={value} key={value}>{value}</option>)}</select></label>
            </div>
            <p className="analysis-caption">Mean recorded volume in mm³; each hemisphere is shown separately with its animal and measurement counts.</p>
            <BarChart data={anatomyBars} />
          </section>
          <section className="analysis-panel" aria-labelledby="quality-heading">
            <div className="analysis-panel-heading"><div><span className="eyebrow">DATA COMPLETENESS</span><h2 id="quality-heading">Quality checks</h2></div></div>
            <div className="quality-counts">
              <span>{summary.quality.missing_field_count} fields with missing values</span>
              <span>{summary.quality.invalid_field_count} fields with invalid values</span>
              <span>{summary.quality.orphan_relationship_count} relationship with orphan rows</span>
              <span>{summary.quality.duplicate_reference_count} duplicate reference groups</span>
            </div>
            <p className="analysis-caption">Bars combine missing and invalid row counts, with the two values shown separately.</p>
            <BarChart data={qualityBars} />
            {orphanRows.map(row => <p className="analysis-caution" key={labelOf(row.relationship)}>{labelOf(row.relationship)}: {formatted(numberOf(row, 'orphan_rows') ?? 0)} orphan rows.</p>)}
            {duplicateRows.length > 0 && <p className="analysis-caution">Duplicate references were found in the reviewed keys.</p>}
            <p className="analysis-caution">Metadata Chunks covers a deterministic sample of 500 metadata IDs; its child-row quality is not a full-table assessment.</p>
          </section>
          <section className="analysis-panel" aria-labelledby="imaging-validation-heading">
            <div className="analysis-panel-heading"><div><span className="eyebrow">SELECTED MRI FILES</span><h2 id="imaging-validation-heading">Prototype imaging metadata</h2></div></div>
            <p className="analysis-caption">Cloud file information is available for {summary.imaging.prototypeSourceCount} selected sources. File details alone do not describe voxel values.</p>
            {summary.imaging.voxelInspections.length > 0
              ? <div className="table-scroll"><table className="research-table"><thead><tr>{Object.keys(summary.imaging.voxelInspections[0]).slice(0, 6).map(key => <th key={key}>{key}</th>)}</tr></thead><tbody>{summary.imaging.voxelInspections.map((row, index) => <tr key={index}>{Object.keys(row).slice(0, 6).map(key => <td key={key}>{labelOf(row[key])}</td>)}</tr>)}</tbody></table></div>
              : <p className="analysis-empty">No bounded voxel inspection results are available.</p>}
            <p className="analysis-caution">Header and voxel findings describe only the small inspected NIfTI subset, not the full collection.</p>
          </section>
        </div>
        <GraphMaker dataset={graph} />
        <section className="analysis-panel analysis-notes" aria-labelledby="analysis-notes-heading">
          <div className="analysis-panel-heading"><h2 id="analysis-notes-heading">Notes</h2></div>
          <ul>
            <li>Recorded study memberships do not establish disease diagnoses.</li>
            <li>Some measurements are missing or unavailable in the source records.</li>
            <li>Differential-expression results compare groups; they are not individual-animal gene-expression measurements.</li>
            <li>The selected MRI display uses a {summary.imaging.prototypeSourceCount}-source prototype collection, not the full imaging database.</li>
            <li>These analyses describe recorded observations and do not establish causation.</li>
            {summary.pca.available && <>
              <li>PCA observation unit: {summary.pca.observationUnit} Duplicate animal-feature measurements averaged: {summary.pca.duplicateMeasurementRowsAveraged ?? 0}.</li>
              <li>PCA feature processing: {summary.pca.standardization} {summary.pca.imputation}</li>
              {(summary.pca.limitations ?? []).map(limitation => <li key={limitation}>{limitation}</li>)}
            </>}
          </ul>
        </section>
      </section>
    </div>
  )
}

export function DataAnalysis() {
  return <AnalysisDashboard />
}
