import { Link, useParams, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { useResearchCatalog, studyNames, valueLabel } from '../data/researchCatalog'
import { animalCharacteristics } from '../data/animalMeasurements'
import { AnimalMeasurements, fieldLabel } from '../components/AnimalMeasurements'
import { ImagingCard } from '../components/ImagingCard'
import { DataError } from '../components/DataStates'
import { downloadCsv } from '../utils/csvExport'
import {
  animalMRIAvailability,
  animalMRIAvailabilityLabel,
  isDerivedSegmentationRecord,
  selectedMRIRecords,
} from '../data/prototypeImaging'

export function AnimalDetails() {
  const { animalId = '' } = useParams()
  const [searchParams, setSearchParams] = useSearchParams()
  const activeView =
    searchParams.get('view') === 'research' ? 'research' : 'imaging'
  function setActiveView(view: 'imaging' | 'research') {
    setSearchParams(
      (current) => {
        const next = new URLSearchParams(current)
        if (view === 'research') next.set('view', view)
        else next.delete('view')
        return next
      },
      { replace: true },
    )
  }
  const catalog = useResearchCatalog()
  const query = useQuery({
    queryKey: ['animal', animalId],
    queryFn: () => animalCharacteristics(animalId),
    enabled: !!animalId,
  })

  if (query.isPending || catalog.isPending) {
    return (
      <div className="record-page-shell">
        <section className="section container" role="status">
          <h1>Animal record</h1>
          <p>Loading animal characteristics and associated scans…</p>
        </section>
      </div>
    )
  }
  if (query.isError || catalog.isError) {
    return (
      <div className="record-page-shell">
        <section className="section container">
          <h1>Animal record</h1>
          <DataError
            onRetry={() => {
              void query.refetch()
              void catalog.refetch()
            }}
          />
        </section>
      </div>
    )
  }

  const animal = query.data
  if (!animal) {
    return (
      <div className="record-page-shell">
        <section className="section container">
          <h1>Animal not found</h1>
          <p>No existing animal record has this identifier.</p>
          <Link to="/database">Return to Database</Link>
        </section>
      </div>
    )
  }

  const images = catalog.data.images.filter(
    (image) => image.animal_id === animalId,
  )
  const mriImages = images.filter(
    (image) =>
      image.image_type === 'MRI' && !isDerivedSegmentationRecord(image),
  )
  const selectedImages = selectedMRIRecords(mriImages)
  const selectedSources = new Set(
    selectedImages.map((image) => image.img_source),
  )
  const otherMriImages = mriImages.filter(
    (image) => !selectedSources.has(image.img_source),
  )
  const segmentations = images.filter(isDerivedSegmentationRecord)
  const otherImaging = images.filter(
    (image) =>
      image.image_type !== 'MRI' && !isDerivedSegmentationRecord(image),
  )
  const availability = animalMRIAvailability(catalog.data.images, animalId)
  const extras = Object.entries(animal).filter(
    ([key]) =>
      ![
        'animal_id',
        'genotype',
        'sex',
        'diet',
        'lifestyle',
        'createdAt',
        'updatedAt',
      ].includes(key),
  )

  return (
    <div className="record-page-shell">
      <section className="container record-page animal-record-page">
      <Link className="text-link" to="/database">
        ← Database
      </Link>
      <div className="record-heading">
        <div>
          <span className="eyebrow">ANIMAL RECORD</span>
          <h1>{animalId}</h1>
          <p className="mri-availability" role="status">
            {animalMRIAvailabilityLabel(availability)}
          </p>
        </div>
        <button
          className="button button-outline record-action-button"
          onClick={() =>
            downloadCsv(
              [animal],
              Object.keys(animal),
              `qial-${animalId}.csv`,
            )
          }
        >
          Export animal CSV
        </button>
      </div>

      <dl className="characteristic-grid">
        {(['genotype', 'sex', 'diet', 'lifestyle'] as const).map((key) => (
          <div key={key}>
            <dt>{fieldLabel(key)}</dt>
            <dd>{valueLabel(animal[key])}</dd>
          </div>
        ))}
      </dl>
      <p className="study-associations">
        <strong>Recorded study associations:</strong>{' '}
        {studyNames(catalog.data, animalId).join(' · ') || 'Not recorded'}
      </p>
      <p className="small-copy">
        Memberships can overlap and do not establish a diagnosis. Scans retain
        their own study assignments. HN denotes humanized NOS2.
      </p>

      <div
        className="animal-view-tabs"
        role="tablist"
        aria-label="Animal record views"
      >
        <button
          id="animal-imaging-tab"
          className={`animal-view-tab${activeView === 'imaging' ? ' is-active' : ''}`}
          role="tab"
          aria-selected={activeView === 'imaging'}
          aria-controls="animal-imaging-panel"
          onClick={() => setActiveView('imaging')}
        >
          MRI Imaging
        </button>
        <button
          id="animal-research-tab"
          className={`animal-view-tab${activeView === 'research' ? ' is-active' : ''}`}
          role="tab"
          aria-selected={activeView === 'research'}
          aria-controls="animal-research-panel"
          onClick={() => setActiveView('research')}
        >
          Research Data
        </button>
      </div>

      <section
        id="animal-imaging-panel"
        aria-labelledby="animal-imaging-tab"
        hidden={activeView !== 'imaging'}
        role="tabpanel"
        tabIndex={0}
      >
        <section id="scans" className="animal-scans">
          <div className="section-heading">
            <div>
              <span className="eyebrow">ASSOCIATED MRI</span>
              <h2>
                {mriImages.length} MRI acquisition
                {mriImages.length === 1 ? '' : 's'}
              </h2>
            </div>
            <Link
              to={`/imaging?q=${encodeURIComponent(animalId)}&collection=all`}
              className="button button-outline record-action-button"
            >
              Search all this animal’s imaging →
            </Link>
          </div>
          {selectedImages.length > 0 && (
            <div className="imaging-grid">
              {selectedImages.map((image) => (
                <ImagingCard
                  key={image.image_id}
                  image={image}
                  images={catalog.data.images}
                  selected
                />
              ))}
            </div>
          )}
          {otherMriImages.length > 0 && (
            <div className="animal-other-mri">
              <h3>
                {selectedImages.length
                  ? 'Other associated MRI records'
                  : 'Associated MRI records'}
              </h3>
              <p className="small-copy">
                MRI not included in the current prototype collection.
              </p>
              <div className="imaging-grid">
                {otherMriImages.map((image) => (
                  <ImagingCard
                    key={image.image_id}
                    image={image}
                    images={catalog.data.images}
                  />
                ))}
              </div>
            </div>
          )}
          {segmentations.length > 0 && (
            <div className="animal-other-mri animal-segmentation-records">
              <h3>
                Associated derived segmentations ({segmentations.length})
              </h3>
              <p className="small-copy">
                Segmentation labels are derived volumes, not independent MRI
                acquisitions.
              </p>
              <div className="imaging-grid">
                {segmentations.map((image) => (
                  <ImagingCard
                    key={image.image_id}
                    image={image}
                    images={catalog.data.images}
                  />
                ))}
              </div>
            </div>
          )}
          {otherImaging.length > 0 && (
            <div className="animal-other-mri">
              <h3>Other associated imaging records</h3>
              <div className="imaging-grid">
                {otherImaging.map((image) => (
                  <ImagingCard
                    key={image.image_id}
                    image={image}
                    images={catalog.data.images}
                  />
                ))}
              </div>
            </div>
          )}
          {mriImages.length === 0 && (
            <p className="small-copy">
              No MRI acquisition is associated with this animal.
            </p>
          )}
        </section>
      </section>
      <section
        id="animal-research-panel"
        aria-labelledby="animal-research-tab"
        className="animal-research-data"
        hidden={activeView !== 'research'}
        role="tabpanel"
        tabIndex={0}
      >
        <details className="measurement-section">
          <summary>Additional recorded characteristics</summary>
          <dl className="metadata-grid">
            {extras.map(([key, value]) => (
              <div key={key}>
                <dt>{fieldLabel(key)}</dt>
                <dd>{valueLabel(value)}</dd>
              </div>
            ))}
          </dl>
        </details>
        <AnimalMeasurements key={animalId} animalId={animalId} />
      </section>
      </section>
    </div>
  )
}
