"""
UAE Shafafiya denial code taxonomy.
SOURCE OF TRUTH for all denial codes. Agents MUST select from this list.
No free-text denial reasons accepted in any AI output.

Categories:
  ELIG  — Eligibility (member, policy, provider)
  AUTH  — Authorisation status / process
  BENX  — Benefit limit exceeded
  CLAI  — Claim level (post-pre-auth, used by ClaimIQ V2)
  CODE  — Coding errors
  DUPL  — Duplicate request
  MNEC  — Medical necessity
  NCOV  — Not covered
  PRCE  — Pricing / tariff
  SURC  — Safety / contraindication
  TIME  — Timely filing
  COPY  — Copay / cost-sharing
  WRNG  — Wrong recipient
"""

# Full list of denial codes per Shafafiya 2025 taxonomy (PRODUCT_BRIEF.md line 191)
DENIAL_CODES: dict[str, str] = {
    # ── Eligibility ──────────────────────────────────────────────────────────
    "ELIG-001": "Invalid Emirates ID format or missing",
    "ELIG-005": "Member not found in insurance database",
    "ELIG-006": "Policy expired or inactive on service date",
    "ELIG-007": "Provider not in network / out-of-network",

    # ── Authorisation ────────────────────────────────────────────────────────
    "AUTH-001": "Authorisation request not received",
    "AUTH-003": "Authorisation expired",
    "AUTH-004": "Authorisation cancelled",
    "AUTH-005": "Service performed outside authorisation validity",
    "AUTH-006": "Service not matching authorised procedure",
    "AUTH-007": "Drug duplicate therapy",
    "AUTH-008": "Multiple authorisations conflict",
    "AUTH-009": "Authorisation issued for different facility",
    "AUTH-010": "Authorisation issued for different clinician",
    "AUTH-011": "Quantity exceeds authorised limit",
    "AUTH-012": "Additional information required",

    # ── Benefit limits ───────────────────────────────────────────────────────
    "BENX-002": "Annual benefit limit exceeded",
    "BENX-005": "Visit count limit exceeded",

    # ── Claim level (used post-claim, ClaimIQ V2) ───────────────────────────
    "CLAI-007": "Activity not matching diagnosis",
    "CLAI-008": "Activity date inconsistent with encounter",
    "CLAI-009": "Encounter type mismatch",
    "CLAI-010": "Missing required clinical data",
    "CLAI-011": "Service description does not match code",
    "CLAI-012": "Quantity unreasonable for procedure",
    "CLAI-014": "Prior auth ID missing or invalid",
    "CLAI-017": "Resubmission outside permitted window",
    "CLAI-018": "Service post-discharge",

    # ── Coding ───────────────────────────────────────────────────────────────
    "CODE-010": "Invalid diagnosis code",
    "CODE-012": "Age-gender inconsistency with code",
    "CODE-013": "Code pair conflict / unbundling",
    "CODE-014": "Invalid procedure code",
    "CODE-015": "Modifier required but missing",

    # ── Duplicates ───────────────────────────────────────────────────────────
    "DUPL-001": "Duplicate of recent submission",
    "DUPL-002": "Already paid / authorised",

    # ── Medical necessity ────────────────────────────────────────────────────
    "MNEC-003": "Service not medically necessary per guidelines",
    "MNEC-004": "Experimental / investigational service",
    "MNEC-005": "Frequency or duration exceeds clinical guidelines",
    "MNEC-006": "Alternative treatment indicated / not exhausted",

    # ── Not covered ──────────────────────────────────────────────────────────
    "NCOV-001": "Service not covered under policy",
    "NCOV-002": "Cosmetic / aesthetic service",
    "NCOV-003": "Service excluded by policy rider",
    "NCOV-025": "Waiting period not satisfied",

    # ── Pricing / tariff ─────────────────────────────────────────────────────
    "PRCE-001": "Price exceeds mandatory tariff",
    "PRCE-002": "Quantity-price mismatch",
    "PRCE-003": "Currency / unit error",
    "PRCE-006": "Bundled service billed separately",
    "PRCE-007": "Inappropriate service level for setting",
    "PRCE-008": "Service-encounter mismatch",
    "PRCE-009": "Excessive frequency",
    "PRCE-010": "Unbundling risk identified",
    "PRCE-011": "Tariff schedule effective date issue",

    # ── Safety / contraindications ───────────────────────────────────────────
    "SURC-001": "Drug-drug interaction",
    "SURC-002": "Drug-diagnosis contraindication",
    "SURC-003": "Procedure-procedure conflict",
    "SURC-004": "Allergy contraindication",
    "SURC-005": "Pregnancy contraindication",
    "SURC-006": "Age-based contraindication",
    "SURC-007": "Comorbidity-based contraindication",
    "SURC-008": "Documented adverse history",

    # ── Time ─────────────────────────────────────────────────────────────────
    "TIME-001": "Request submitted outside permitted window",
    "TIME-002": "Resubmission past 45-day deadline",
    "TIME-003": "Late submission",

    # ── Cost sharing ─────────────────────────────────────────────────────────
    "COPY-001": "Patient share calculation error",

    # ── Wrong recipient ──────────────────────────────────────────────────────
    "WRNG-001": "Wrong receiver / payer mismatch",
}


def is_valid_denial_code(code: str | None) -> bool:
    if not code:
        return False
    return code in DENIAL_CODES


def filter_to_valid_codes(codes: list[str] | None) -> list[str]:
    """Filter a list of denial codes, dropping any not in the taxonomy."""
    if not codes:
        return []
    return [c for c in codes if c in DENIAL_CODES]


def all_codes_for_prompt() -> str:
    """Format the full taxonomy for inclusion in agent prompts."""
    lines = []
    for code, description in DENIAL_CODES.items():
        lines.append(f"  {code}: {description}")
    return "\n".join(lines)


def codes_by_category() -> dict[str, list[tuple[str, str]]]:
    grouped: dict[str, list[tuple[str, str]]] = {}
    for code, desc in DENIAL_CODES.items():
        category = code.split("-")[0]
        grouped.setdefault(category, []).append((code, desc))
    return grouped
