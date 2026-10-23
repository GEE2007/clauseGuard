import React, { useState } from 'react';
import { NavLink, Link } from 'react-router-dom';

/**
 * Navbar Component
 * Streamlined editorial legal-tech navigation bar supporting routing,
 * active state highlights, and responsive mobile menu toggle.
 */
function Navbar() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const closeMobile = () => {
    setMobileMenuOpen(false);
  };

  return (
    <header className="navbar">
      <div className="navbar-container">
        {/* Brand Logo & Wordmark */}
        <Link to="/" className="brand-lockup" onClick={closeMobile}>
          <div className="seal-emblem">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" className="seal-svg">
              <path d="M12 2L4 5V11.5C4 16.5 7.4 21.1 12 22.3C16.6 21.1 20 16.5 20 11.5V5L12 2Z" />
              <path d="M9 12L11 14L15 9" />
            </svg>
          </div>
          <div>
            <span className="brand-wordmark">CLAUSEGUARD</span>
            <span className="brand-subtext">CONTRACT RISK INTELLIGENCE</span>
          </div>
        </Link>

        {/* Mobile Hamburger Toggle */}
        <button
          className="mobile-toggle-btn"
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          aria-label="Toggle navigation menu"
        >
          <span className={`bar ${mobileMenuOpen ? 'open' : ''}`} />
          <span className={`bar ${mobileMenuOpen ? 'open' : ''}`} />
          <span className={`bar ${mobileMenuOpen ? 'open' : ''}`} />
        </button>

        {/* Primary Navigation Links */}
        <nav className={`nav-links ${mobileMenuOpen ? 'nav-mobile-open' : ''}`}>
          <NavLink
            to="/"
            end
            className={({ isActive }) => `nav-item ${isActive ? 'nav-active' : ''}`}
            onClick={closeMobile}
          >
            Home
          </NavLink>
          <NavLink
            to="/analyze"
            className={({ isActive }) => `nav-item ${isActive ? 'nav-active' : ''}`}
            onClick={closeMobile}
          >
            Analyze Contract
          </NavLink>
          <NavLink
            to="/about"
            className={({ isActive }) => `nav-item ${isActive ? 'nav-active' : ''}`}
            onClick={closeMobile}
          >
            About
          </NavLink>
        </nav>
      </div>
    </header>
  );
}

export default Navbar;
