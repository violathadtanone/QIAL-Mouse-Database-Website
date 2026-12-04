import { Link } from 'react-router-dom'
import { ResearchStats } from '../components/ResearchStats'
import { ScanPreview } from '../components/ScanPreview'
import { PageHeaderIllustration } from '../components/PageHeaderIllustration'
import { useOpenAssistant } from '../components/AssistantContext'
import { Icon } from '../components/Icon'

export function Home() {
  const openAssistant = useOpenAssistant()
  return (
    <div className="home-page">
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
              Developed by the Quantitative Imaging and Analysis Lab at Duke
              University, QIAL-DB supports research and education through access
              to small-animal imaging and recorded characteristics, behavior,
              and anatomical measurements where available.
            </p>
            <a
              className="text-link home-lab-link"
              href="https://sites.duke.edu/qial/"
              target="_blank"
              rel="noreferrer"
            >
              Learn about QIAL research ↗
            </a>
            <nav className="home-explore-actions" aria-label="Explore QIAL-DB">
              <Link to="/database" className="button button-primary">
                Explore Database
              </Link>
              <Link to="/imaging" className="button button-outline">
                Explore MRI Imaging
              </Link>
              <button
                type="button"
                className="button home-assistant-action"
                onClick={(event) => openAssistant(event.currentTarget)}
              >
                <Icon name="sparkle" />
                Ask the AI Research Assistant
              </button>
            </nav>
            <div className="home-context">
              <span>DUKE UNIVERSITY</span>
              <span>PUBLIC READ-ONLY ACCESS</span>
            </div>
            <div className="home-illustration-stage">
              <PageHeaderIllustration variant="home" />
            </div>
          </div>
          <div className="home-imaging-feature">
            <div className="feature-index">
              <span>QIAL MRI · VERIFIED SEGMENTATION</span>
              <span>NEUROGLANCER VIEW</span>
            </div>
            <ScanPreview variant="hero" showSourceDetails={false} />
          </div>
        </div>

        <ResearchStats />
      </section>
      <section className="home-contact-section">
        <div className="container home-contact-grid">
          <div className="home-contact-artwork">
            <img
              src={`${import.meta.env.BASE_URL}branding/duke-research-saves-lives.png`}
              alt="Duke Research Saves Lives"
              width="447"
              height="447"
            />
          </div>
          <article>
            <span className="eyebrow">ABOUT THE LAB</span>
            <h2>About QIAL</h2>
            <p>
              The Quantitative Imaging and Analysis Lab at Duke University
              integrates biomedical imaging, genetics and behavioral research to
              investigate brain structure, connectivity and neurological
              conditions.
            </p>
            <a
              className="button button-primary"
              href="https://sites.duke.edu/qial/"
              target="_blank"
              rel="noreferrer"
            >
              Visit QIAL Website
            </a>
          </article>
          <article>
            <span className="eyebrow">DUKE UNIVERSITY</span>
            <h2>Contact Us</h2>
            <p className="contact-name">Professor Alexandra Badea</p>
            <p className="contact-role">
              Associate Professor in Radiology, Neurology and Biomedical
              Engineering
            </p>
            <p>Duke University</p>
            <a className="contact-email" href="mailto:alexandra.badea@duke.edu">
              alexandra.badea@duke.edu
            </a>
            <a
              className="button button-outline"
              href="https://bme.duke.edu/people/alexandra-badea/"
              target="_blank"
              rel="noreferrer"
            >
              Faculty Profile
            </a>
          </article>
        </div>
      </section>
    </div>
  )
}
