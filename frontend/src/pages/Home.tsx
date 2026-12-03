import { Link } from 'react-router-dom'
import { ResearchStats } from '../components/ResearchStats'
import { ScanPreview } from '../components/ScanPreview'

export function Home() {
  return (
    <>
      <section className="neuro-home">
        <div className="container home-hero-grid">
          <div className="home-heading">
            <span className="eyebrow">
              QUANTITATIVE IMAGING AND ANALYSIS LAB · DUKE UNIVERSITY
            </span>
            <h1>
              Quantitative Imaging
              <br />
              <span>Research Database</span>
            </h1>
            <p>
              An openly accessible, image-centric resource connecting small
              animal imaging with recorded characteristics, behavior, and
              anatomical measurements where available.
            </p>
            <nav className="home-explore-actions" aria-label="Explore QIAL-DB">
              <Link to="/database" className="button button-primary">
                Explore Database
              </Link>
              <Link to="/imaging" className="button button-outline">
                Explore Imaging
              </Link>
            </nav>
            <div className="home-context">
              <span>DUKE UNIVERSITY</span>
              <span>PUBLIC READ-ONLY ACCESS</span>
            </div>
          </div>
          <div className="home-imaging-feature">
            <div className="feature-index">
              <span>QIAL MRI · VERIFIED SEGMENTATION</span>
              <span>NEUROGLANCER VIEW</span>
            </div>
            <ScanPreview variant="hero" />
          </div>
        </div>

        <ResearchStats />
      </section>

      <section className="container home-about">
        <span className="eyebrow">ABOUT THE DATABASE</span>
        <div>
          <p>
            Developed by the Quantitative Imaging and Analysis Lab at Duke
            University, QIAL-DB supports research and education through access
            to small animal imaging and associated research information.
          </p>
          <a
            className="text-link"
            href="https://sites.duke.edu/qial/"
            target="_blank"
            rel="noreferrer"
          >
            Scientific context and laboratory research ↗
          </a>
        </div>
      </section>
    </>
  )
}
