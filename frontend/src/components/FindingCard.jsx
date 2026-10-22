import React from 'react';

/**
 * FindingCard Component
 * Styled as an excerpt from a legal dossier:
 * - Editorial typography with serif headers
 * - Monospace parchment-like contract excerpts
 * - Refined status badges (muted tones, brass accents)
 * - Clear distinction for non-detected risks
 */
function FindingCard({ finding, index }) {
  const {
    risk,
    found,
    severity = 'none',
    quote,
    page,
    explanation,
    quote_verified = false,
  } = finding;

  // Format category names cleanly
  const formatRiskTitle = (name) => {
    if (!name) return 'Risk Factor';
    return name
      .split('_')
      .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
      .join(' ');
  };

  const severityBadgeClass = {
    high: 'badge-high',
    medium: 'badge-medium',
    low: 'badge-low',
    none: 'badge-clean',
  }[severity] || 'badge-neutral';

  const indexPadded = String(index + 1).padStart(2, '0');

  return (
    <article className={`clause-card ${found ? `card-severity-${severity}` : 'card-clean'}`}>
      <div className="clause-card-header">
        <div className="clause-title-group">
          <span className="clause-index">§ {indexPadded}</span>
          <h3 className="clause-name">{formatRiskTitle(risk)}</h3>
        </div>

        <div className="clause-badges">
          {found ? (
            <>
              <span className={`status-pill ${severityBadgeClass}`}>
                {severity.toUpperCase()} RISK
              </span>
              <span
                className={`verification-tag ${quote_verified ? 'verified-true' : 'verified-false'}`}
                title={
                  quote_verified
                    ? `Exact quote confirmed on page ${page}`
                    : 'Quote unverified on reported page'
                }
              >
                {quote_verified ? `Verified (p. ${page})` : 'Unverified Page'}
              </span>
            </>
          ) : (
            <span className="status-pill badge-clean">
              Not Detected
            </span>
          )}
        </div>
      </div>

      <div className="clause-card-body">
        {found ? (
          <>
            <div className="clause-explanation">
              <span className="field-caption">LEGAL ANALYSIS</span>
              <p className="explanation-prose">{explanation || 'No assessment notes recorded.'}</p>
            </div>

            {quote && (
              <div className="legal-excerpt-box">
                <div className="excerpt-header">
                  <span className="excerpt-label">DOCUMENT EXCERPT</span>
                  {page > 0 && <span className="excerpt-page-tag">PAGE {page}</span>}
                </div>
                <blockquote className="excerpt-quote">
                  "{quote}"
                </blockquote>
              </div>
            )}
          </>
        ) : (
          <div className="clean-clause-notice">
            <span className="clean-dot" />
            <p className="clean-text">
              No atypical, one-sided, or onerous terms detected in the retrieved context for this category.
            </p>
          </div>
        )}
      </div>
    </article>
  );
}

export default FindingCard;
