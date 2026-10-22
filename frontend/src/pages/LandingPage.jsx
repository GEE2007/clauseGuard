import React from 'react';
import { Link } from 'react-router-dom';

/**
 * LandingPage Component
 * Editorial legal-tech hero introduction, product benefits,
 * clear "Analyze a Contract" CTA, and architectural transparency.
 */
function LandingPage() {
  return (
    <div className="landing-stage">
      {/* Editorial Hero */}
      <section className="landing-hero">
        <div className="hero-eyebrow">
          <span className="eyebrow-accent">§</span>
          <span>ENTERPRISE CONTRACT VERIFICATION</span>
        </div>
        <h1 className="landing-title">
          Know what you’re signing before you execute.
        </h1>
        <p className="landing-lead">
          ClauseGuard provides automated semantic clause inspection for commercial, freelance, and operational
          agreements. Discover unilateral termination provisions, uncapped liabilities, non-mutual indemnities,
          and evergreen renewal clauses in seconds.
        </p>

        <div className="landing-cta-row">
          <Link to="/analyze" className="btn-primary-hero">
            Analyze a Contract Now
          </Link>
          <Link to="/about" className="btn-secondary-hero">
            Review Risk Methodology
          </Link>
        </div>
      </section>

      {/* Feature Capabilities Grid */}
      <section className="capabilities-section">
        <div className="section-meta-header">
          <span className="section-num">01</span>
          <div className="section-label-group">
            <span className="section-kicker">ASSESSMENT SCOPE</span>
            <h2 className="section-title">Critical Contractual Risk Dimensions</h2>
          </div>
        </div>

        <div className="capabilities-grid">
          <div className="capability-card">
            <span className="cap-num">I.</span>
            <h3>Termination & Convenience</h3>
            <p>
              Scans for cancellation without cause, inadequate cure notice periods, asymmetrical forfeiture,
              and excessive early exit penalties.
            </p>
          </div>

          <div className="capability-card">
            <span className="cap-num">II.</span>
            <h3>Liability Limitations</h3>
            <p>
              Detects uncapped damages, absence of mutual liability limitations, and disclaimers that leave the
              weaker party fully exposed to catastrophic claims.
            </p>
          </div>

          <div className="capability-card">
            <span className="cap-num">III.</span>
            <h3>Automatic Renewal Traps</h3>
            <p>
              Identifies evergreen clauses, strict non-renewal notification deadlines, and perpetual extension
              commitments without affirmative consent.
            </p>
          </div>

          <div className="capability-card">
            <span className="cap-num">IV.</span>
            <h3>Payment & Withholding</h3>
            <p>
              Flags arbitrary payment withholding rights, undefined milestone triggers, and terms that permit
              unilateral deduction of contractor fees.
            </p>
          </div>
        </div>
      </section>

      {/* Verification Integrity Callout */}
      <section className="integrity-callout">
        <div className="integrity-body">
          <span className="integrity-kicker">RIGOROUS VERIFICATION ARCHITECTURE</span>
          <h3 className="integrity-title">Every Quote Mathematically Verified Against Source Text</h3>
          <p className="integrity-text">
            Unlike generic AI chat tools that summarize or hallucinate contract terms, ClauseGuard’s pipeline
            employs section-aware chunking, local FAISS dense vector retrieval, and deterministic quote verification.
            Every cited clause must match the exact PDF page text before it is elevated to the risk scorecard.
          </p>
        </div>
        <div className="integrity-action">
          <Link to="/analyze" className="btn-integrity">
            Test With Sample Contract
          </Link>
        </div>
      </section>

      {/* Mandatory Disclaimer */}
      <div className="landing-disclaimer-card">
        <span className="disclaimer-title">INFORMATIONAL PURPOSE ONLY</span>
        <p className="disclaimer-text">
          ClauseGuard is an assistive analytical instrument designed to accelerate document review. It does not
          constitute formal legal advice or substitute for the counsel of an attorney admitted to practice in
          your jurisdiction.
        </p>
      </div>
    </div>
  );
}

export default LandingPage;

