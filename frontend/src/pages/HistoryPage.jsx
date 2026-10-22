import React from 'react';
import { Link } from 'react-router-dom';

/**
 * HistoryPage Component
 * Dedicated analysis history screen.
 * Honestly discloses that persistent document records are not yet enabled in the backend,
 * avoiding any fabrication of fake historical contract records.
 */
function HistoryPage() {
  return (
    <div className="history-stage">
      <div className="section-meta-header">
        <span className="section-num">§</span>
        <div className="section-label-group">
          <span className="section-kicker">HISTORICAL LOG</span>
          <h1 className="section-title">Contract Analysis History</h1>
        </div>
      </div>

      <div className="history-status-card">
        <div className="history-icon-frame">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" className="history-icon">
            <path d="M12 8V12L15 15" />
            <circle cx="12" cy="12" r="9" />
          </svg>
        </div>

        <div className="history-notice-content">
          <span className="history-badge">EPHEMERAL RUNTIME ACTIVE</span>
          <h2 className="history-headline">Persistent Analysis History Not Yet Configured</h2>
          <p className="history-body">
            ClauseGuard currently operates as an on-demand, stateless analysis engine. Uploaded PDF contracts are
            written to temporary storage, analyzed in memory through FAISS vector indexing, and immediately purged from
            the server following completion.
          </p>

          <div className="history-tech-box">
            <h4>Backend Persistence Roadmap</h4>
            <ul>
              <li><strong>Database Layer:</strong> Requires PostgreSQL / SQLite schema to store user profiles and finding records.</li>
              <li><strong>Encrypted Document Vault:</strong> Secure Cloud Storage / S3 with customer-managed encryption keys (CMEK).</li>
              <li><strong>Audit Logging:</strong> Timestamped immutable verification records for legal compliance.</li>
            </ul>
          </div>

          <div className="history-action-row">
            <Link to="/analyze" className="btn-primary-dashboard">
              Run New Contract Analysis
            </Link>
            <Link to="/about" className="btn-secondary-hero">
              Read Security & Privacy Docs
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}

export default HistoryPage;

