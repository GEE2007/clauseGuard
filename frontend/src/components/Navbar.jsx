import React, { useState } from 'react';
import { NavLink, Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

/**
 * Navbar Component
 * Editorial legal-tech navigation bar supporting routing, active state highlights,
 * mobile menu toggle, and honest authentication user dropdown states.
 */
function Navbar() {
  const { currentUser, logout } = useAuth();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    setDropdownOpen(false);
    navigate('/');
  };

  const closeMobile = () => {
    setMobileMenuOpen(false);
    setDropdownOpen(false);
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
            to="/dashboard"
            className={({ isActive }) => `nav-item ${isActive ? 'nav-active' : ''}`}
            onClick={closeMobile}
          >
            Dashboard
          </NavLink>
          <NavLink
            to="/analyze"
            className={({ isActive }) => `nav-item ${isActive ? 'nav-active' : ''}`}
            onClick={closeMobile}
          >
            Analyze Contract
          </NavLink>
          <NavLink
            to="/history"
            className={({ isActive }) => `nav-item ${isActive ? 'nav-active' : ''}`}
            onClick={closeMobile}
          >
            Analysis History
          </NavLink>
          <NavLink
            to="/about"
            className={({ isActive }) => `nav-item ${isActive ? 'nav-active' : ''}`}
            onClick={closeMobile}
          >
            About
          </NavLink>

          {/* Authentication Actions */}
          <div className="nav-auth-cluster">
            {currentUser ? (
              <div className="user-dropdown-container">
                <button
                  className="user-profile-btn"
                  onClick={() => setDropdownOpen(!dropdownOpen)}
                  aria-haspopup="true"
                  aria-expanded={dropdownOpen}
                >
                  <span className="user-avatar-circle">{currentUser.initials}</span>
                  <span className="user-name-label">{currentUser.name}</span>
                  <span className="dropdown-caret">▾</span>
                </button>

                {dropdownOpen && (
                  <div className="dropdown-flyout">
                    <div className="dropdown-header">
                      <span className="dropdown-email">{currentUser.email}</span>
                      <span className="dropdown-session-note">Frontend Demo Session</span>
                    </div>
                    <div className="dropdown-divider" />
                    <button
                      className="dropdown-item"
                      onClick={() => {
                        setDropdownOpen(false);
                        closeMobile();
                        navigate('/dashboard');
                      }}
                    >
                      Workspace Dashboard
                    </button>
                    <button
                      className="dropdown-item dropdown-logout"
                      onClick={handleLogout}
                    >
                      Sign Out
                    </button>
                  </div>
                )}
              </div>
            ) : (
              <div className="auth-action-buttons">
                <Link to="/login" className="btn-nav-login" onClick={closeMobile}>
                  Sign In
                </Link>
                <Link to="/signup" className="btn-nav-signup" onClick={closeMobile}>
                  Create Account
                </Link>
              </div>
            )}
          </div>
        </nav>
      </div>
    </header>
  );
}

export default Navbar;

