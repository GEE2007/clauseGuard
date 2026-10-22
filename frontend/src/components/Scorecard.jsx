import React from 'react';

/**
 * Scorecard Component
 * Redesigned as an editorial executive briefing.
 * Displays overall risk assessment, breakdown numbers, and synthetic-mode advisory.
 */
function Scorecard({ scorecard, filename, fakeMode, notice, allFindings = [] }) {
  if (!scorecard) return null;

  const severityMeta = {
    high: {
      label: 'Elevated Risk Detected',
      desc: 'Significant terms require immediate review or negotiation.',
      badgeClass: 'badge-high',
    },
    medium: {
      label: 'Moderate Risk Identified',
      desc: 'Certain clauses warrant closer scrutiny and clarification.',
      badgeClass: 'badge-medium',
    },
    low: {
      label: 'Low / Standard Risk',
      desc: 'Minor terms flagged; generally within typical commercial bounds.',
      badgeClass: 'badge-low',
    },
    no_findings: {
      label: 'Standard Terms / No High Risks',
      desc: 'No high or medium severity risks identified in evaluated clauses.',
      badgeClass: 'badge-clean',
    },
  }[scorecard.overall_risk] || {
    label: (scorecard.overall_risk || 'Reviewed').toUpperCase(),
    desc: 'Analysis completed across targeted risk categories.',
    badgeClass: 'badge-neutral',
  };

  // Calculate severity breakdown count from findings
  const counts = { high: 0, medium: 0, low: 0, clean: 0 };
  allFindings.forEach((f) => {
    if (f.found && f.quote_verified) {
      if (f.severity === 'high') counts.high += 1;
      else if (f.severity === 'medium') counts.medium += 1;
      else if (f.severity === 'low') counts.low += 1;
    } else if (!f.found) {
      counts.clean += 1;
    }
  });

  return (
    <div className="briefing-scorecard">
      {fakeMode && notice && (
        <div className="simulated-advisory">
          <div className="advisory-pill">SIMULATION</div>
          <div className="advisory-body">
            <strong>Demonstration Mode:</strong> {notice}
          </div>
        </div>
      )}

      <div className="scorecard-top">
        <div className="briefing-title-area">
          <span className="eyebrow-tag">EXECUTIVE ASSESSMENT</span>
          <h2 className="briefing-headline">{severityMeta.label}</h2>
          <p className="briefing-sub">{severityMeta.desc}</p>
          <div className="briefing-doc-ref">
            <span className="doc-ref-label">Target Instrument:</span>
            <span className="doc-ref-name">{filename || 'Contract.pdf'}</span>
          </div>
        </div>

        <div className="overall-verdict-card">
          <div className="verdict-count-box">
            <span className="verdict-number">{scorecard.total_risks}</span>
            <span className="verdict-label">
              {scorecard.total_risks === 1 ? 'Actionable Risk' : 'Actionable Risks'}
            </span>
          </div>
          <div className={`verdict-tier-badge ${severityMeta.badgeClass}`}>
            {scorecard.overall_risk.toUpperCase()}
          </div>
        </div>
      </div>

      {/* Severity Distribution Strip */}
      <div className="distribution-strip">
        <div className="dist-item dist-high">
          <span className="dist-count">{counts.high}</span>
          <span className="dist-label">High Severity</span>
        </div>
        <div className="dist-divider" />
        <div className="dist-item dist-medium">
          <span className="dist-count">{counts.medium}</span>
          <span className="dist-label">Medium Severity</span>
        </div>
        <div className="dist-divider" />
        <div className="dist-item dist-low">
          <span className="dist-count">{counts.low}</span>
          <span className="dist-label">Low Severity</span>
        </div>
        <div className="dist-divider" />
        <div className="dist-item dist-clean">
          <span className="dist-count">{counts.clean}</span>
          <span className="dist-label">Clear / Not Found</span>
        </div>
      </div>
    </div>
  );
}

export default Scorecard;
