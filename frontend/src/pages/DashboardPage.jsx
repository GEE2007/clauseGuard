import React from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

/**
 * DashboardPage Component
 * Client executive workspace displaying overview stats, prompt to start new analysis,
 * and an honest empty state for recent analyses (explaining persistence roadmap).
 */
function DashboardPage() {
  const { currentUser } = useAuth();

  return (
    <div className="dashboard-stage">
      {/* Welcome Banner */}
      <section className="dashboard-welcome-card">
        <div className="welcome-meta">
          <span className="eyebrow-accent-sm">§ CLIENT WORKSPACE</span>
          <h1 className="welcome-title">
            {currentUser ? `Welcome back, ${currentUser.name}` : 'Contract Intelligence Overview'}
          </h1>
          <p className="welcome-sub">
            Review document risk profiles, trigger clause assessments, and inspect contract verification telemetry.
          </p>
        </div>

        <div className="welcome-action">
          <Link to="/analyze" className="btn-primary-dashboard">
            + New Analysis
          </Link>
        </div>
      </section>

      {/* Metrics Row */}
      <section className="dashboard-metrics-grid">
        <div className="metric-box">
          <span className="metric-caption">SUPPORTED RISK CHECKS</span>
          <span className="metric-val">4</span>
          <span className="metric-detail">Termination, Liability, Renewals, Payment</span>
        </div>

        <div className="metric-box">
          <span className="metric-caption">RETRIEVAL ENGINE</span>
          <span className="metric-val">FAISS</span>
          <span className="metric-detail">all-MiniLM-L6-v2 dense vector space</span>
        </div>

        <div className="metric-box">
          <span className="metric-caption">SOURCE VERIFICATION</span>
          <span className="metric-val">100%</span>
          <span className="metric-detail">Exact substring matching per PDF page</span>
        </div>
      </section>

      {/* Recent Analyses Section with Honest Empty State */}
      <section className="recent-analyses-section">
        <div className="section-meta-header">
          <span className="section-num">01</span>
          <div className="section-label-group">
            <span className="section-kicker">DOCUMENTS ARCHIVE</span>
            <h2 className="section-title">Recent Contract Analyses</h2>
          </div>
        </div>

        <div className="recent-empty-card">
          <div className="empty-symbol">📑</div>
          <h3 className="empty-heading">No Persisted Analyses On Record</h3>
          <p className="empty-body">
            You currently have no saved analyses. The ClauseGuard analysis engine processes uploads ephemerally in
            local memory and removes temporary PDF files immediately after execution.
          </p>
          <div className="persistence-notice">
            <span className="badge-notice-tag">SYSTEM NOTICE</span>
            <span>
              Contract persistence requires connecting an account database (e.g. SQLite / PostgreSQL). All analysis
              runs remain active for the duration of your browser session.
            </span>
          </div>
          <Link to="/analyze" className="btn-empty-action">
            Upload Contract for Inspection
          </Link>
        </div>
      </section>
    </div>
  );
}

export default DashboardPage;

