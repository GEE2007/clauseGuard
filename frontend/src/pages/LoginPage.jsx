import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

/**
 * LoginPage Component
 * Provides a functional login interface while transparently noting that
 * accounts currently run as simulated frontend demo sessions until a backend
 * user database (e.g. SQLite / PostgreSQL + JWT) is configured.
 */
function LoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const { login } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!email) return;

    // Login to local in-memory session (no passwords stored)
    login(email);
    navigate('/dashboard');
  };

  return (
    <div className="auth-stage">
      <div className="auth-card">
        <div className="auth-header">
          <span className="eyebrow-accent-sm">§ COUNSEL PORTAL</span>
          <h1 className="auth-title">Sign In to ClauseGuard</h1>
          <p className="auth-sub">Access your contract intelligence workspace.</p>
        </div>

        {/* Honest Disclosure Banner */}
        <div className="auth-demo-banner">
          <span className="demo-tag">BACKEND NOTICE</span>
          <p>
            The backend authentication service is not connected yet. Signing in establishes an in-memory session for
            navigation and UI demonstration. Passwords are never sent or stored.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="auth-form">
          <div className="form-field">
            <label htmlFor="email-input" className="form-label">
              Professional Email Address
            </label>
            <input
              id="email-input"
              type="email"
              required
              placeholder="counsel@firm.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="form-input"
            />
          </div>

          <div className="form-field">
            <label htmlFor="password-input" className="form-label">
              Password
            </label>
            <input
              id="password-input"
              type="password"
              required
              placeholder="••••••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="form-input"
            />
          </div>

          <button type="submit" className="btn-auth-submit">
            Sign In to Workspace
          </button>
        </form>

        <div className="auth-footer-nav">
          <span>Don't have an account yet?</span>
          <Link to="/signup" className="auth-link">
            Create an Account
          </Link>
        </div>
      </div>
    </div>
  );
}

export default LoginPage;

