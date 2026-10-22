import React, { useState } from 'react';
import DropZone from '../components/DropZone';
import Scorecard from '../components/Scorecard';
import FindingCard from '../components/FindingCard';

/**
 * AnalyzePage Component
 * Full-featured contract inspection workspace.
 * Reuses DropZone, Scorecard, and FindingCard with the existing FastAPI backend integration.
 */
function AnalyzePage() {
  const [selectedFile, setSelectedFile] = useState(null);
  const [fakeMode, setFakeMode] = useState(true); // Default to true so tests work without Gemini quota
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [analysisResult, setAnalysisResult] = useState(null);

  const apiUrl = import.meta.env.VITE_API_URL || 'http://localhost:8000';

  const handleFileSelect = (file) => {
    setSelectedFile(file);
    setError(null);
  };

  const handleAnalyze = async () => {
    if (!selectedFile) return;

    setLoading(true);
    setError(null);

    const formData = new FormData();
    formData.append('file', selectedFile);

    const endpoint = `${apiUrl}/analyze?fake_mode=${fakeMode}`;

    try {
      const response = await fetch(endpoint, {
        method: 'POST',
        body: formData,
      });

      const data = await response.json().catch(() => null);

      if (!response.ok) {
        const detailMessage =
          data && data.detail
            ? typeof data.detail === 'string'
              ? data.detail
              : JSON.stringify(data.detail)
            : `Request failed with status ${response.status} (${response.statusText})`;
        throw new Error(detailMessage);
      }

      if (!data || !data.scorecard) {
        throw new Error('Received unexpected response format from server.');
      }

      setAnalysisResult(data);
    } catch (err) {
      console.error('Analysis error:', err);
      if (err.name === 'TypeError' && err.message.includes('fetch')) {
        setError(
          `Unable to connect to the backend at ${apiUrl}. Please verify the FastAPI server is running and CORS is configured.`
        );
      } else {
        setError(err.message || 'An unexpected error occurred during analysis.');
      }
    } finally {
      setLoading(false);
    }
  };

  // Sort findings: high -> medium -> low -> not found
  const getSortedFindings = (findings = []) => {
    const severityWeight = {
      high: 3,
      medium: 2,
      low: 1,
      none: 0,
    };

    return [...findings].sort((a, b) => {
      if (a.found && !b.found) return -1;
      if (!a.found && b.found) return 1;

      const weightA = severityWeight[a.severity] || 0;
      const weightB = severityWeight[b.severity] || 0;
      return weightB - weightA;
    });
  };

  return (
    <div className="analyze-stage">
      {/* Page Header & Mode Controls */}
      <div className="analyze-top-bar">
        <div>
          <span className="eyebrow-accent-sm">§ DOCUMENT REVIEW ENVIRONMENT</span>
          <h1 className="analyze-page-title">Analyze Contract Instrument</h1>
        </div>

        <div className="analyze-mode-toggle-wrap">
          <label className="sim-mode-control" title="Run with deterministic test fixtures (no Gemini quota used)">
            <span className="control-label">SIMULATED TEST MODE</span>
            <input
              type="checkbox"
              checked={fakeMode}
              onChange={(e) => setFakeMode(e.target.checked)}
              disabled={loading}
              className="control-switch"
            />
          </label>
        </div>
      </div>

      {/* Ingestion Section */}
      <section className="ingestion-section">
        <div className="section-meta-header">
          <span className="section-num">01</span>
          <div className="section-label-group">
            <span className="section-kicker">DOCUMENT INGESTION</span>
            <h2 className="section-title">Upload Agreement PDF</h2>
          </div>
        </div>

        <div className="ingestion-body">
          <DropZone
            selectedFile={selectedFile}
            onFileSelect={handleFileSelect}
            disabled={loading}
          />

          <div className="ingestion-actions">
            <div className="security-notice">
              <svg className="shield-tiny" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
              </svg>
              <span>Local ephemeral extraction • No permanent document storage</span>
            </div>

            <button
              className="btn-analyze"
              onClick={handleAnalyze}
              disabled={!selectedFile || loading}
            >
              {loading ? (
                <span className="btn-loading-flex">
                  <span className="spinner-inline" />
                  Reviewing Agreement...
                </span>
              ) : (
                'Analyze Contract'
              )}
            </button>
          </div>
        </div>
      </section>

      {/* Active Analysis State */}
      {loading && (
        <section className="status-banner banner-loading">
          <div className="spinner-lg" />
          <div className="status-copy">
            <h3 className="status-title">Executing Multi-Stage Verification Pipeline</h3>
            <p className="status-detail">
              Parsing PDF pagination • Segmenting clause-aware chunks • Indexing with FAISS • Retrieving semantic precedents
            </p>
          </div>
        </section>
      )}

      {/* Error State */}
      {error && !loading && (
        <section className="status-banner banner-error">
          <div className="status-icon-wrap">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="alert-svg">
              <circle cx="12" cy="12" r="10" />
              <line x1="12" y1="8" x2="12" y2="12" />
              <line x1="12" y1="16" x2="12.01" y2="16" />
            </svg>
          </div>
          <div className="status-copy">
            <h3 className="status-title">Review Interrupted</h3>
            <p className="status-detail">{error}</p>
          </div>
        </section>
      )}

      {/* Empty State */}
      {!analysisResult && !loading && !error && (
        <section className="empty-editorial">
          <div className="empty-decor-line" />
          <div className="empty-columns">
            <div className="empty-col">
              <span className="col-num">I.</span>
              <h4>Termination Risk</h4>
              <p>Identifies unilateral cancellation rights, penalty clauses, and short notice windows.</p>
            </div>
            <div className="empty-col">
              <span className="col-num">II.</span>
              <h4>Liability & Indemnity</h4>
              <p>Uncovers uncapped damages, asymmetrical indemnities, and disclaimer gaps.</p>
            </div>
            <div className="empty-col">
              <span className="col-num">III.</span>
              <h4>Evergreen & Renewals</h4>
              <p>Surfaces auto-renewals, strict opt-out deadlines, and perpetual extension commitments.</p>
            </div>
          </div>
        </section>
      )}

      {/* Results Presentation */}
      {analysisResult && !loading && (
        <section className="results-suite">
          <div className="section-meta-header">
            <span className="section-num">02</span>
            <div className="section-label-group">
              <span className="section-kicker">ASSESSMENT DOSSIER</span>
              <h2 className="section-title">Risk Findings & Verification</h2>
            </div>
          </div>

          <Scorecard
            scorecard={analysisResult.scorecard}
            filename={analysisResult.filename}
            fakeMode={analysisResult.fake_mode}
            notice={analysisResult.notice}
            allFindings={analysisResult.all_findings}
          />

          <div className="findings-stream">
            {getSortedFindings(analysisResult.all_findings).map((finding, idx) => (
              <FindingCard key={finding.risk} finding={finding} index={idx} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

export default AnalyzePage;

