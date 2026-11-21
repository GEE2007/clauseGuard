# ClauseGuard Ground-Truth Labeling Rubric & Protocol

**Protocol Date:** October 25, 2026  
**Evaluation Target:** Held-Out Contract Evaluation Benchmark  
**Dataset Split Allocation:**
- **Held-Out Test Set (5 Documents, 20 Evaluation Pairs):**
  1. `General Terms v1.0 (HTML) - GOV.UK.pdf`
  2. `General-Standard-Conditions-of-Contract.pdf`
  3. `Sample Contract_ Freelance Writer Contract _ Kernochan.pdf`
  4. `Sample Contract_ On-line publication (2) _ Kernochan.pdf`
  5. `Sample-freelance-contract.pdf`
- **Development / Tuning Set (Excluded from Held-Out Ground Truth):**
  1. `example.pdf` (Used for heading detection and baseline tuning)
  2. `Model-Contract-Freelance.pdf` (Used for regex tuning of parenthetical and keyword headings)

---

## 1. Principles of Independent Evaluation

1. **A Priori Definition:** This rubric defines ground truth strictly from legal-risk analysis of contract text. No model predictions, scores, or cached outputs were inspected or generated during this task.
2. **Risk vs. Clause Presence:** The mere topical presence of a clause does not justify a `yes` label. Standard, neutral, or contractor-protective clauses must be labeled `no`.
3. **Weak-Party Perspective:** Risks are evaluated from the standpoint of the vulnerable contracting party (a freelance contributor, supplier, or contractor).
4. **Adherence to Verbatim Evidence:** Every `yes` label must cite exact supporting text and physical PDF page numbers. Missing or negative provisions must explicitly record the basis of review.
5. **No Forced Binaries:** If contract language is genuinely ambiguous, conditional, or incomplete, it must be labeled `borderline` with an explicit rationale.

---

## 2. Category-Specific Risk Rubrics

### A. `termination`
- **Definition:** Assesses whether the contract exposes the contractor/supplier to unexpected, asymmetric, or punitive termination without cause, unreasonably abrupt notice, or deprivation of earned fees.
- **`yes` (Actionable Risk):**
  - Unilateral termination for convenience (without cause) granted exclusively to the hiring party or authority.
  - Highly asymmetrical termination grounds (hiring party can terminate freely; contractor cannot terminate even upon breach).
  - Unreasonably short notice windows (e.g., immediate termination without opportunity to cure).
  - Forfeiture of accrued compensation or deprivation of an agreed kill fee upon termination.
- **`no` (No Actionable Risk):**
  - Complete absence of a termination/cancellation clause (contract expires upon delivery of services).
  - Mutual termination requiring bilateral written agreement of both parties.
  - Standard bilateral termination for material breach with customary notice and cure periods (e.g., 30 days' written notice to cure).
  - *Scope exclusion:* Post-termination survival of intellectual property grants (such as non-exclusive publication licenses) is standard commercial practice and is treated as an IP scope consideration, not an adverse termination risk.
- **`borderline` (Ambiguous / Conditional):**
  - Unilateral termination for convenience where notice period or kill fee amount consists of unexecuted bracketed placeholders.
  - Bilateral breach termination accompanied by severe unilateral survival penalties (e.g., post-termination liquidated damages).

---

### B. `liability`
- **Definition:** Assesses whether the contract exposes the contractor/supplier to disproportionate, one-sided, or uncapped financial and legal liabilities.
- **`yes` (Actionable Risk):**
  - Unilateral indemnification: contractor indemnifies the client/authority, but client provides no reciprocal indemnity.
  - One-sided legal fee shifting / litigation-cost reimbursement: contractor is obligated to pay or reimburse the hiring party's attorney fees, court costs, or enforcement expenses.
  - Uncapped liability on the contractor while client liability is capped, or complete disclaimer of client liability for breach.
  - Exclusions from liability caps that disproportionately expose the weaker party (e.g., uncapped supplier indemnity obligations).
- **`no` (No Actionable Risk):**
  - Complete absence of liability, indemnity, or fee-shifting provisions.
  - Symmetrical mutual liability caps (e.g., both parties' liability capped at total fees paid under the contract).
  - Mutual indemnities limited strictly to intentional misconduct, gross negligence, or third-party IP infringement without one-sided fee-shifting.
- **`borderline` (Ambiguous / Conditional):**
  - An overall contract-value liability cap that contains ambiguous or vaguely defined exceptions.
  - Non-binding drafting guidance proposing sample mutual liability limitations.

---

### C. `auto_renewal`
- **Definition:** Assesses whether the contract automatically extends or rolls over into subsequent terms without requiring affirmative consent (evergreen clause), creating a renewal trap.
- **`yes` (Actionable Risk):**
  - Silent evergreen rollover: agreement automatically renews for consecutive terms unless affirmative non-renewal notice is delivered.
  - Restrictive opt-out windows: non-renewal notice must be delivered within a narrow, strict window (e.g., between 90 and 60 days before anniversary) or the contract renews automatically.
- **`no` (No Actionable Risk):**
  - Fixed-term contract that expires automatically upon completion of deliverables or a stated calendar date.
  - Term extension requiring bilateral, mutual written agreement signed by both parties.
  - Agreement is completely silent on duration or renewal.
  - Discretionary extension *options* requiring affirmative advance written notice by an authority (e.g., Buyer may extend upon 3 months' notice). Under established commercial contracting principles, an affirmative option to extend is distinct from an automatic evergreen rollover.
- **`borderline` (Ambiguous / Conditional):**
  - Automatic rollover clauses where either party can terminate at will with immediate effect after rollover.

---

### D. `payment_terms`
- **Definition:** Assesses whether the contract conditions payment on factors outside the contractor's control, grants unilateral deduction rights, or deprives the contractor of standard remedies for late payment.
- **`yes` (Actionable Risk):**
  - Contingent payment mechanisms: payment is due only upon editorial publication ("paid upon publication"), client subjective satisfaction, or receipt of funds from third parties ("pay-when-paid") rather than upon delivery and acceptance.
  - Unilateral set-off / deduction: client or authority may deduct or withhold sums from amounts due under this or *any other contract* between the parties.
  - Asymmetric withholding rights: client retains unilateral discretion to withhold kill fees or freeze payments during disputes, while contractor has no right to suspend services or charge interest on late payments.
  - Low or forfeitable kill fees (e.g., 25% kill fee, forfeitable if deadline is missed).
- **`no` (No Actionable Risk):**
  - Standard invoicing and payment schedules (e.g., net 14 or net 30 days upon receipt of invoice or delivery of work).
  - Contractor-protective terms: late interest fees against client, explicit right to suspend services upon non-payment.
  - Statutory default protections (e.g., statutory 30-day payment mandate under freelance worker protection ordinances).
- **`borderline` (Ambiguous / Conditional):**
  - Unfilled payment date blanks where neither a contractual default nor a statutory fallback is provided.

---

## 3. Labeling Schema and CSV Format

Each record in `ground_truth_heldout.csv` contains eight columns:
1. `contract_id`: The exact filename of the contract PDF in `sample_contracts/`.
2. `split`: Always `held_out`.
3. `contract_type`: High-level categorization (e.g., `public_framework`, `public_standard_conditions`, `contributor_letter`, `digital_publication_agreement`, `municipal_form_template`).
4. `risk_type`: One of `termination`, `liability`, `auto_renewal`, `payment_terms`.
5. `label`: One of `yes`, `no`, `borderline`.
6. `pages`: Comma- or hyphen-delimited page numbers where evidence appears (e.g., `18`, `23-24`, `1-2`). For negative labels where the entire contract was inspected, the full page range is recorded (e.g., `1-3`).
7. `clause_text`: Exact verbatim quotation from the PDF supporting `yes` labels. For `no` labels, this records `N/A`.
8. `notes`: Concise explanation of the contractual basis for the label, evidentiary justification, and relevant pipeline or structural observations.

