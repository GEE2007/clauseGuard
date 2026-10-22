import React from 'react';
import { Link } from 'react-router-dom';

/**
 * AboutPage Component
 * Explains ClauseGuard's purpose, supported risk categories,
 * underlying verification architecture, known limitations, and legal disclaimers.
 */
function AboutPage() {
  return (
    <div className="about-stage">
      <div className="section-meta-header">
        <span className="section-num">§</span>
        <div className="section-label-group">
          <span className="section-kicker">SYSTEM ARCHITECTURE & METHODOLOGY</span>
          <h1 className="section-title">About ClauseGuard</h1>
        </div>
      </div>

      <div className="about-editorial-grid">
        {/* Mission Statement */}
        <div className="about-card about-lead-card">
          <span className="field-caption">THE MISSION</span>
          <h2 className="about-heading">Defending the weaker party in commercial agreements.</h2>
          <p className="about-prose">
            Standard commercial contracts, master services agreements, and vendor forms are notoriously drafted
            to favor the issuing party. Freelancers, contractors, and tenants frequently encounter hidden liabilities,
            onerous indemnity obligations, and unannounced automatic renewal provisions that create substantial financial exposure.
          </p>
          <p className="about-prose">
            ClauseGuard serves as an automated risk intelligence layer, identifying high-risk clauses and verifying
            them directly against the PDF text before human execution.
          </p>
        </div>

        {/* Supported Risk Scope */}
        <div className="about-card">
          <span className="field-caption">EVALUATION FRAMEWORK</span>
          <h3 className="about-heading-sm">Supported Risk Dimensions</h3>
          <ul className="about-list">
            <li>
              <strong>Termination for Convenience:</strong> Scans notice periods, unilateral cancellation rights,
              and early termination penalties.
            </li>
            <li>
              <strong>Liability Limitations:</strong> Detects unlimited damages exposure, disclaimers of liability,
              and lack of mutual liability caps.
            </li>
            <li>
              <strong>Automatic Renewals:</strong> Flags evergreen clauses and tight cancellation windows that force
              unintended term extensions.
            </li>
            <li>
              <strong>Payment & Withholding:</strong> Identifies unilateral invoice withholding, late fees, and unfair
              payment schedule delays.
            </li>
          </ul>
        </div>

        {/* Architectural Principles */}
        <div className="about-card">
          <span className="field-caption">VERIFICATION ENGINE</span>
          <h3 className="about-heading-sm">Zero-Hallucination Philosophy</h3>
          <p className="about-prose">
            Unlike conversational LLM tools that summarize entire documents at once, ClauseGuard enforces strict
            structural grounding:
          </p>
          <ul className="about-list">
            <li><strong>Section-Aware Chunking:</strong> Preserves headings and cross-page clause continuity.</li>
            <li><strong>Dense Retrieval:</strong> Local Sentence Transformers (`all-MiniLM-L6-v2`) and FAISS indexes retrieve top clause candidates.</li>
            <li><strong>Quote Verification:</strong> Every finding quote is normalized and strictly matched against the reported page's raw text.</li>
          </ul>
        </div>

        {/* Operational Limitations */}
        <div className="about-card">
          <span className="field-caption">SYSTEM BOUNDARIES</span>
          <h3 className="about-heading-sm">Known Limitations</h3>
          <ul className="about-list">
            <li><strong>Text-Based PDFs Only:</strong> Scanned image-only PDFs without OCR text layers are rejected.</li>
            <li><strong>Stateless Execution:</strong> No user database or persistent document archiving is currently connected.</li>
            <li><strong>Specialized Scope:</strong> Targets core operational risks; does not assess tax, patent validity, or international cross-border compliance.</li>
          </ul>
        </div>
      </div>

      {/* Formal Disclaimer Box */}
      <div className="about-disclaimer-box">
        <span className="disclaimer-title">LEGAL DISCLAIMER & TERMS OF USE</span>
        <p className="disclaimer-text">
          ClauseGuard is an AI-powered document review utility designed strictly for preliminary informational, educational,
          and assistive workflow purposes. It does not provide legal representation, legal advice, attorney consultations,
          or actionable formal legal opinions. No attorney-client relationship is formed through the use of this application.
          Users must consult with qualified, licensed legal counsel before executing or altering any legally binding instrument.
        </p>
      </div>
    </div>
  );
}

export default AboutPage;

