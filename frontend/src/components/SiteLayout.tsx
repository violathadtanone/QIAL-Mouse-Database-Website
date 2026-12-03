import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { AssistantContext } from './AssistantContext'
import { Icon } from './Icon'
import { Assistant } from '../pages/Assistant'

export function Brand() {
  return (
    <Link to="/" className="brand" aria-label="QIAL-DB home">
      <img
        src={`${import.meta.env.BASE_URL}branding/qial-db-logo-light.svg`}
        alt="QIAL"
        width="768"
        height="478"
      />
    </Link>
  )
}

export function SiteLayout() {
  const [menuOpen, setMenuOpen] = useState(false)
  const [assistantOpen, setAssistantOpen] = useState(false)
  const menuButton = useRef<HTMLButtonElement>(null)
  const assistantButton = useRef<HTMLButtonElement>(null)
  const assistantOpener = useRef<HTMLElement | null>(null)
  const location = useLocation()

  const openAssistant = useCallback((trigger?: HTMLElement) => {
    if (trigger) assistantOpener.current = trigger
    setAssistantOpen(true)
    setMenuOpen(false)
  }, [])

  const closeAssistant = useCallback(() => {
    setAssistantOpen(false)
    requestAnimationFrame(() => {
      const opener = assistantOpener.current
      ;(opener?.isConnected ? opener : assistantButton.current)?.focus()
    })
  }, [])

  useEffect(() => {
    function handleEscape(event: KeyboardEvent) {
      if (event.key !== 'Escape') return
      if (assistantOpen) {
        closeAssistant()
      } else if (menuOpen) {
        setMenuOpen(false)
        menuButton.current?.focus()
      }
    }
    window.addEventListener('keydown', handleEscape)
    return () => window.removeEventListener('keydown', handleEscape)
  }, [assistantOpen, menuOpen, closeAssistant])

  useEffect(() => {
    if (location.pathname === '/assistant') {
      openAssistant()
    }
    setMenuOpen(false)
    window.scrollTo({ top: 0, behavior: 'instant' })
    const path = location.pathname === '/assistant' ? '/' : location.pathname
    const title =
      path === '/'
        ? 'Quantitative Imaging Research Database'
        : path.startsWith('/database')
          ? 'Database'
          : path === '/analysis'
            ? 'Data Visualisation'
            : path.startsWith('/animals/')
              ? 'Animal record'
              : path.startsWith('/imaging/')
                ? 'MRI Imaging record'
                : 'MRI Imaging'
    document.title = `QIAL-DB — ${title}`
  }, [location.pathname, openAssistant])

  return (
    <AssistantContext.Provider value={openAssistant}>
      <a
        className="skip-link"
        href="#main"
        onClick={(event) => {
          event.preventDefault()
          document.getElementById('main')?.focus()
          document.getElementById('main')?.scrollIntoView()
        }}
      >
        Skip to content
      </a>
      <header className="site-header">
        <div className="container header-inner">
          <Brand />
          <button
            ref={menuButton}
            className="menu-button"
            aria-label={menuOpen ? 'Close navigation' : 'Open navigation'}
            aria-expanded={menuOpen}
            aria-controls="main-navigation"
            onClick={() => setMenuOpen((current) => !current)}
          >
            <Icon name={menuOpen ? 'close' : 'menu'} />
          </button>
          <nav
            id="main-navigation"
            className={menuOpen ? 'navigation is-open' : 'navigation'}
            aria-label="Main navigation"
          >
            <NavLink to="/" end>
              Home
            </NavLink>
            <NavLink to="/database">Database</NavLink>
            <NavLink to="/imaging">MRI Imaging</NavLink>
            <NavLink to="/analysis">Data Visualisation</NavLink>
            <button
              ref={assistantButton}
              type="button"
              className="assistant-nav"
              aria-controls="assistant-panel"
              aria-expanded={assistantOpen}
              onClick={(event) => {
                if (assistantOpen) closeAssistant()
                else openAssistant(event.currentTarget)
              }}
            >
              <Icon name="sparkle" />
              <span>AI Assistant</span>
            </button>
          </nav>
          <span className="header-context">
            Small animal imaging
            <br />
            <strong>Research data access</strong>
          </span>
        </div>
      </header>
      <main id="main" tabIndex={-1}>
        <Outlet />
      </main>
      <footer className="site-footer">
        <div className="container footer-bottom">
          <span>Public read-only research access</span>
          <span>QIAL-DB · Independent proof of concept</span>
        </div>
      </footer>
      <Assistant open={assistantOpen} onClose={closeAssistant} />
    </AssistantContext.Provider>
  )
}
