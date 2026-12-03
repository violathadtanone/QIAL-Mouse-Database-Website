import { Link } from 'react-router-dom'
import { Icon } from '../components/Icon'
import { DatasetFigure } from '../components/DatasetFigure'
import { ResearchTerms } from '../components/ResearchTerms'

export function About() {
  return (
    <>
      <section className="page-intro">
        <div className="container">
          <span className="eyebrow">QUANTITATIVE IMAGING AND ANALYSIS LAB</span>
          <h1>About QIAL</h1>
          <p>
            Research at Duke University relating quantitative imaging to
            genetics, environmental factors, behavior, and anatomy in mouse
            models.
          </p>
        </div>
      </section>
      <section className="section">
        <div className="container about-imaging">
          <DatasetFigure placement="about" />
          <div>
            <span className="eyebrow">FROM THE QIAL COLLECTION</span>
            <h2>QIAL imaging data</h2>
            <p>
              Every imaging preview on this platform comes from the existing
              QIAL research dataset, with its original record identifiers
              preserved.
            </p>
          </div>
        </div>
        <div className="container about-content">
          <div>
            <span className="eyebrow">THE SCIENTIFIC CONTEXT</span>
            <h2>Mouse-model imaging research</h2>
          </div>
          <div className="prose">
            <p>
              Professor Alexandra Badea’s research investigates Alzheimer’s
              disease through mouse models, examining relationships between
              genetic background, environmental factors, behavior, brain
              structure, and connectivity.
            </p>
            <p>
              MRI, diffusion imaging, tractography, and quantitative anatomical
              measurements offer complementary ways to investigate brain
              organization and potential imaging biomarkers.
            </p>
            <p>
              QIAL-DB links imaging with animal characteristics, behavioral
              assessments, and imaging-derived measurements, where available.
              The recovered database has Alzheimer’s and cardiovascular image
              assignments. Cancer is a registered study category with no
              directly assigned imaging records currently available.
            </p>
            <p>
              The Alzheimer’s research includes APOE replacement mouse models.
              HN denotes humanized NOS2; genotype categories such as APOE44 and
              APOE44HN remain distinct. Historical RNA-seq functionality is
              described in the database manuscript, but the recovered
              subject-level RNAseq table is empty. Gene identifiers and
              group-level differential-expression results do not establish
              gene-expression measurements for an individual animal.
            </p>
            <a
              href="https://sites.duke.edu/qial/"
              target="_blank"
              rel="noreferrer"
              className="text-link"
            >
              Visit the QIAL research website <Icon name="external" />
            </a>
          </div>
        </div>
        <div className="container about-affiliations">
          <span className="eyebrow">
            RESEARCH CONNECTIONS AT DUKE UNIVERSITY
          </span>
          <div>
            <span>Radiology</span>
            <span>Neurology</span>
            <span>Brain Imaging and Analysis Center</span>
          </div>
        </div>
        <div className="container about-content about-platform">
          <div>
            <span className="eyebrow">ABOUT THIS PLATFORM</span>
            <h2>About this database</h2>
          </div>
          <div className="prose">
            <p>
              This independent proof of concept complements the QIAL research
              website. Researchers, students, and the public can review
              available study summaries and MRI previews. More detailed data
              access is planned.
            </p>
            <p>
              Scientific values and recorded relationships are preserved.
              Missing data and collection limitations are shown explicitly. The
              platform supports research and education; it does not provide
              clinical interpretation.
            </p>
            <Link to="/explore" className="text-link">
              Explore the collection <Icon name="arrow" />
            </Link>
          </div>
        </div>
        <div className="container">
          <ResearchTerms
            terms={[
              'genotype',
              'apoe',
              'hn',
              'vivo',
              'mri',
              'diffusion',
              'fa',
              't1',
              't1weighted',
              'ct',
              'mwm',
              'nor',
              'fc',
              'multimodal',
              'fair',
              'segmentation',
              'orientation',
              'nifti',
              'neuroglancer',
            ]}
          />
        </div>
      </section>
    </>
  )
}
