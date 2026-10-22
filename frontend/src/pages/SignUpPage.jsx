import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

/**
 * SignUpPage Component
 * Provides a functional account creation form with clear explanation
 * that true persistence requires an authentication service & database.
 */
function SignUpPage() {
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [organization, setOrganization] = useState('');
  const [password, setPassword] = useState('');
  const { signup } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!email) return;

    // Register user into in-memory session
    signup(name, email);
    navigate('/dashboard');
  };

  return (
    <div className="auth-stage">
      <div className="auth-card">
        <div className="auth-header">
          <span className="eyebrow-accent-sm">§ NEW REGISTRATION</span>
          <h1 className="auth-title">Create Counsel Account</h1>
          <p className="auth-sub">Set up your automated document review environment.</p>
        </div>

        {/* Honest Architecture Disclosure */}
        <div className="auth-demo-banner">
          <span className="demo-tag">BACKEND NOTICE</span>
          <p>
            ClauseGuard currently runs as a stateless backend. Submitting this form activates an in-memory session for
            testing the frontend interface. No sensitive credentials or credentials are persisted.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="auth-form">
          <div className="form-field">
            <label htmlFor="name-input" className="form-label">
              Full Name or Title
            </label>
            <input
              id="name-input"
              type="text"
              required
              placeholder="e.g. Jane Doe, Esq."
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="form-input"
            />
          </div>

          <div className="form-field">
            <label htmlFor="email-input" className="form-label">
              Professional Email Address
            </label>
            <input
              id="email-input"
              type="email"
              required
              placeholder="counsel@company.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="form-input"
            />
          </div>

          <div className="form-field">
            <label htmlFor="org-input" className="form-label">
              Organization or Firm (Optional)
            </label>
            <input
              id="org-input"
              type="text"
              placeholder="Doe & Partners LLP"
              value={organization}
              onChange={(e) => setOrganization(e.target.value)}
              className="form-input"
            />
          </div>

          <div className="form-field">
            <label htmlFor="password-input" className="form-label">
              Create Password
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
            Create Account & Enter
          </button>
        </form>

        <div className="auth-footer-nav">
          <span>Already registered?</span>
          <Link to="/login" className="auth-link">
            Sign In Here
          </Link>
        </div>
      </div>
    </div>
  );
}

export default SignUpPage;

