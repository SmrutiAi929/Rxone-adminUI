"""
Maternity Schemes Database & Utilities for GIVA Agent.
Gujarat Government Initiatives for Pregnant Women: Comprehensive Benefits Guide.
Follows the Artemis pattern of structured data management for telephony.
Document Version: December 2025 | Next Update: June 2026
"""

# ---------------------------------------------------------------------------
# Part 1: Overview of Major Schemes
# ---------------------------------------------------------------------------

MATERNITY_SCHEMES = [
    {
        "name": "1. Mukhyamantri Matrushakti Yojana (MMY)",
        "objective": "Ensure nutritional support to pregnant women from conception through 1,000 days (till child turns 2 years).",
        "benefit": "Monthly nutrition kits/ration items (e.g., chana, tuver dal, oil, fortified food) delivered to eligible beneficiaries.",
        "eligibility": [
            "Pregnant women carrying their first child",
            "Economically weaker sections (EWS) residents of Gujarat",
            "Registered in TeCHO+ system or enrolled at Anganwadi/health worker list",
            "Must have valid proof of residency (Aadhaar, ration card, voter ID)"
        ],
        "documents": [
            "ANC card",
            "Aadhaar",
            "Bank passbook copy",
            "TeCHO+ registration receipt (if issued separately)"
        ],
        "application_process": "Through Anganwadi centres, TeCHO+ portal (1000d.gujarat.gov.in), or primary health centres.",
        "milestones": [
            "Enrolment: First 6 months of pregnancy",
            "Nutrition kit delivery: Monthly from enrolment till child turns 2 years",
            "Tracker: TeCHO+ or Mamta card"
        ],
        "enrolment_steps": [
            "Step 2.1: Check eligibility (first pregnancy, EWS, Gujarat residency, TeCHO+ registration)",
            "Step 2.2: Register at Anganwadi with ANC card, Aadhaar, bank passbook copy, TeCHO+ receipt",
            "Step 2.3: Complete MMY form (Gujarati/Hindi); provide consent and thumb impression/signature",
            "Step 2.4: Receive monthly nutrition kit; sign/OTP confirm receipt each month"
        ],
        "kit_contents_note": "Items typically include chana, tuver dal, groundnut, oil, fortified flour, etc.",
        "portal": "1000d.gujarat.gov.in | Mobile app: Sandes (Google Play Store)",
        "timeline": "Enrolment within 6 months of pregnancy; nutrition support continues till child turns 2 years."
    },
    {
        "name": "2. NAMO Shree Scheme (New 2024-2025)",
        "objective": "Provide direct cash assistance to pregnant and lactating women from vulnerable categories to promote institutional delivery and post-natal care.",
        "benefit": "Approximately ₹12,000 provided in multiple instalments linked to completion of antenatal care (ANC), institutional delivery, and child vaccination milestones.",
        "eligibility": [
            "Pregnant or lactating women of Gujarat",
            "Belonging to one or more of: SC/ST category, NFSA ration card holders, PM-JAY beneficiaries, or other government-identified vulnerable groups",
            "Family annual income below approximately ₹8 lakh per year",
            "Registered pregnancy with valid ANC card or TeCHO+ registration"
        ],
        "documents": [
            "Aadhaar (woman and spouse)",
            "Bank account details (woman's name)",
            "Pregnancy registration number (from Mamta/ANC card)",
            "Category proofs (caste certificate, NFSA ration card, PM-JAY ID copy, etc.)"
        ],
        "application_process": "Online application through notified state portal or e-Seva centres; OR registration at health facility (CHC/PHC/UPHC) by health worker. Required documents: Aadhaar, bank account details, pregnancy registration number, category proofs.",
        "milestones": [
            "First instalment: Upon registration and completion of minimum ANC visits in first trimester",
            "Second instalment: At institutional delivery (hospital discharge)",
            "Third instalment: Upon completion of child's vaccination schedule (specific milestones)"
        ],
        "instalment_note": "First instalment (e.g. ₹4,000 or as notified) upon minimum ANC in 1st trimester; expected 2–3 weeks post-verification.",
        "enrolment_steps": [
            "Step 3.1: Check category eligibility (SC/ST, NFSA, PM-JAY, or vulnerable); verify family income below ₹8 lakh",
            "Step 3.2: Apply online at myScheme.gov.in or state portal / e-Seva / CSC; complete form with Aadhaar, bank details, pregnancy registration number, category proof",
            "Step 3.3: Health facility verifies pregnancy, ANC registration, category, bank–Aadhaar link (7–10 days)",
            "Step 3.4: First instalment credited 2–3 weeks post-verification after minimum ANC in 1st trimester"
        ],
        "portal": "myScheme.gov.in and state-specific portals listed in scheme notification.",
        "timeline": "Application during 1st or 2nd trimester; instalments released subject to ANC and delivery milestones."
    },
    {
        "name": "3. Kasturba Poshan Sahay Yojana (KPSY)",
        "objective": "Provide cash assistance to below-poverty-line (BPL) pregnant women for nutrition and vaccination-linked incentives.",
        "benefit": "₹6,000 in structured instalments linked to ANC completion, institutional delivery, and child vaccination milestones.",
        "eligibility": [
            "BPL pregnant women (or expanded income criterion per district notification)",
            "Up to 3 children (does not apply to 4th and subsequent pregnancies)",
            "Residing in specified districts where Indira Gandhi Maternity scheme is not operational",
            "Valid BPL ration card or official BPL status"
        ],
        "documents": [
            "BPL ration card (or official BPL certificate)",
            "Aadhaar card (woman)",
            "Bank passbook or post-office savings account pass",
            "ANC registration slip"
        ],
        "application_process": "Register with Female Health Worker (FHW) or Auxiliary Nurse Midwife (ANM) during first ANC visit (within first 6 months of pregnancy). Provide bank or post-office account details for direct transfer. Submit required documents.",
        "milestones": [
            "1st instalment: Early ANC completion (typically 4 visits as per NRHM); approx. ₹2,000; 2–4 weeks post-ANC completion",
            "2nd instalment: Delivery in institutional setting",
            "Final instalment: Child vaccination completion"
        ],
        "payment": "Direct bank transfer or post-office savings account deposit.",
        "enrolment_steps": [
            "Step 4.1: Check district coverage (ANM/FHW or block office); verify BPL status; confirm first/second/third pregnancy",
            "Step 4.2: Register with FHW/ANM on Mamta Day (usually 1st Saturday) or any ANC day; bring BPL card, Aadhaar, bank/post-office pass, ANC slip",
            "Step 4.3: ANM fills KPSY form; provide thumb impression and mobile; account details and expected dates recorded",
            "Step 4.4: First instalment (approx. ₹2,000) 2–4 weeks post-ANC completion"
        ],
        "timeline": "Enrolment within first 6 months of pregnancy; complete schedule extends 12+ months post-delivery."
    },
    {
        "name": "4. Vandan Matru Yojana (State Maternity Benefit)",
        "objective": "Support economically weaker pregnant and lactating women with maternity benefits including wage-loss compensation and nutrition support.",
        "benefit": "Direct cash support (amount as per state notification) provided to eligible pregnant and lactating women, with linkage to ANC completion and child immunisation.",
        "eligibility": [
            "Pregnant and lactating women",
            "Economically weaker sections (EWS) as defined by state",
            "Residents of Gujarat",
            "Registered with Anganwadi, ASHA, or health facility"
        ],
        "documents": [
            "Residency proof",
            "Income/EWS certificate",
            "Bank details",
            "ANC registration"
        ],
        "application_process": "State Women & Child Development (WCD) centres, Anganwadi, or health facility. Approach Anganwadi, ASHA, or WCD office with ANC card and bank details; submit income/EWS certificate; register and receive updates at Mamta Day.",
    },
    {
        "name": "5. Pradhan Mantri Matru Vandana Yojana (PMMVY) – Central Scheme",
        "objective": "Provide conditional cash assistance for the first living child to promote institutional delivery and child immunisation.",
        "benefit": "₹5,000 in three instalments across pregnancy and post-natal period.",
        "eligibility": [
            "Pregnant women carrying their first living child",
            "All eligible beneficiaries excluding regular government employees and their spouses",
            "Residents of India (including Gujarat)"
        ],
        "documents": [
            "Aadhaar of mother and father",
            "Bank passbook (woman's name)",
            "Mamta/ANC card",
            "Institutional delivery certificate (for 2nd instalment)",
            "Child immunisation card (for 3rd instalment)",
            "Non-employee certificate if government employee"
        ],
        "application_process": "Register through Anganwadi worker, ASHA, or online portal (myScheme.gov.in). Submit PMMVY application form with required documents. Provide bank account details for direct transfer. Track status through Mamta card and RCH portal.",
        "milestones": [
            "First Instalment (₹1,000): Upon early registration in ANC and Mamta card/RCH registration within first 150 days of pregnancy",
            "Second Instalment (₹2,000): Upon completion of minimum ANC check-ups and institutional delivery",
            "Third Instalment (₹2,000): Upon completion of child's prescribed vaccination schedule"
        ],
        "enrolment_steps": [
            "Step 5.1: Verify first child status (no previous living children)",
            "Step 5.2: Online: myScheme.gov.in, search 'Pradhan Mantri Matru Vandana', fill with woman's Aadhaar, LMP, ANC details, spouse Aadhaar, bank account. Offline: Anganwadi/ANM with printed form (Gujarati/Hindi/English)",
            "Step 5.3: Submit Aadhaar (woman & husband), ANC card copy, bank passbook copy; non-employee certificate if applicable",
            "Step 5.4: Track: 1st ₹1,000 after early ANC (within 150 days LMP); 2nd ₹2,000 after institutional delivery (submit delivery certificate); 3rd ₹2,000 after full immunisation (12–18 months)"
        ],
        "portal": "myScheme.gov.in | pmsma.mohfw.gov.in (PMSMA portal)",
        "timeline": "Apply in 1st or 2nd trimester; receive final instalment after complete child vaccination. PMMVY has strict 90-day deadline for 2nd instalment (delivery) claim.",
    },
    {
        "name": "6. Janani Suraksha Yojana (JSY) – Institutional Delivery Incentive",
        "objective": "Encourage institutional delivery by providing cash incentive to mother and health worker facilitating safe delivery.",
        "benefit": "Mother: ₹600 (for normal delivery) or higher (for complications). Health worker incentive: encourages facility-based care quality.",
        "eligibility": "Pregnant women delivering in government hospitals, CHCs, PHCs with delivery services, or empanelled private facilities (PM-JAY/JSY).",
        "documents": [
            "ANC card / Mamta card",
            "JSY/PMMVY registration details",
            "Aadhaar card",
            "Bank passbook"
        ],
        "application_process": "No separate enrolment. Register for delivery at government facility or identified private hospital empanelled under PM-JAY/JSY. Present JSY/PMMVY registration details at admission. Hospital staff process cash incentive post-delivery directly to woman's bank account. JSY and delivery-linked instalments (PMMVY 2nd, NAMO Shree 2nd, KPSY 2nd) credited 2–4 weeks post-discharge.",
        "delivery_steps": [
            "Step 7.1: Plan delivery at government CHC/PHC or empanelled private facility with obstetric and newborn care",
            "Step 7.2: Admission with ANC/Mamta card, scheme registration details, Aadhaar, bank passbook; notify staff of all enrolled schemes",
            "Step 7.3: Ensure hospital issues institutional delivery certificate, child birth certificate, discharge summary with scheme benefit details",
            "Step 7.4: Verify JSY and delivery-linked amounts in bank within 2–4 weeks"
        ]
    }
]

# ---------------------------------------------------------------------------
# Part 2: Universal Eligibility & Documentation Framework
# ---------------------------------------------------------------------------

UNIVERSAL_ELIGIBILITY_CRITERIA = {
    "Residency": "Must be permanent or registered resident of Gujarat with proof (Aadhaar, ration card, voter ID, driving license, etc.)",
    "Pregnancy Registration": "Registered pregnancy with ANC card, Mamta card, TeCHO+, hospital slip, or Anganwadi registration",
    "Income/Category": "Varies by scheme: BPL, EWS, SC/ST, NFSA card holder, PM-JAY beneficiary, or no income cap (PMMVY)",
    "Bank Account": "Active bank or post-office savings account in beneficiary's name for Direct Benefit Transfer (DBT)",
    "Mobile Number": "Active mobile number registered with Aadhaar for OTP and updates",
    "Age": "No strict upper age limit; most schemes target reproductive age group (15–49 years)",
    "Marital Status": "Schemes cover married women; some cover unmarried/separated (case-by-case per district notification)",
}

ESSENTIAL_DOCUMENTS_CHECKLIST = {
    "for_all_schemes": [
        "Aadhaar card (woman)",
        "Bank passbook or account proof (in woman's name)",
        "Mobile number (registered with Aadhaar)",
        "Proof of pregnancy (ANC card, Mamta card, hospital discharge slip, or health worker registration)"
    ],
    "category_specific": [
        "BPL/APL ration card (for KPSY, some PMMVY variants)",
        "Caste certificate (SC/ST) – for NAMO Shree",
        "Income certificate (for EWS verification)",
        "PM-JAY/Ayushman Bharat card copy (if applicable for NAMO Shree)",
        "Marriage certificate or spouse Aadhaar (for PMMVY)"
    ],
    "post_delivery": [
        "Hospital discharge summary or delivery certificate",
        "Child's birth certificate",
        "Child's immunisation card (for vaccination-linked instalments)"
    ],
}

# ---------------------------------------------------------------------------
# Part 3: Step-by-Step Enrolment Process (Phases)
# ---------------------------------------------------------------------------

ENROLMENT_PHASES = {
    "phase_1_early_pregnancy": {
        "title": "Phase 1: Early Pregnancy Registration (Weeks 1–8)",
        "steps": [
            "Step 1.1: Visit government health facility (SC, PHC, CHC, UPHC, or Anganwadi) upon positive pregnancy test; request ASHA/ANM/FHW to register pregnancy.",
            "Step 1.2: Health worker records LMP, EDD, address, contact, family composition, income category, bank details, category proof.",
            "Step 1.3: Receive ANC card (Mamta/RCH card), TeCHO+ slip, list of ANC dates. Ensure name, Aadhaar, bank account are correct to avoid delay in DBT."
        ]
    },
    "phase_2_scheme_enrolment": {
        "title": "Phase 2: Scheme Enrolment (Weeks 8–16)",
        "note": "Enrol in MMY, NAMO Shree, KPSY, PMMVY as per eligibility (see scheme-specific steps above)."
    },
    "phase_3_delivery": {
        "title": "Phase 3: Institutional Delivery & Benefit Realization (Week 37–42)",
        "steps": [
            "Plan delivery at government or empanelled private facility.",
            "Admission with ANC card, scheme details, Aadhaar, bank passbook; notify staff of all enrolled schemes.",
            "Obtain institutional delivery certificate, birth certificate, discharge summary.",
            "JSY and delivery-linked instalments credited 2–4 weeks post-discharge."
        ]
    },
    "phase_4_post_natal": {
        "title": "Phase 4: Post-Natal Follow-Up & Vaccination (Weeks 1–18 months post-delivery)",
        "steps": [
            "Step 8.1: Attend post-natal check-ups (Day 3, 7, 42); maintain post-natal card.",
            "Step 8.2: Register child's birth; obtain birth certificate.",
            "Step 8.3: Complete full immunisation (0–18 months as per national schedule: BCG, OPV, HepB, DPT/IPV/PCV/Rotavirus, Measles, boosters).",
            "Step 8.4: Health worker verifies immunisation and processes final instalments (PMMVY 3rd, NAMO Shree 3rd, KPSY final); credit 2–3 weeks post-verification. Keep immunisation card accessible."
        ]
    },
}

# ---------------------------------------------------------------------------
# Part 4: Complaint Resolution & Support Channels
# ---------------------------------------------------------------------------

COMPLAINT_ESCALATION = {
    "benefit_not_received": ["Anganwadi worker / ANM", "Block WCD / Health Officer", "District WCD / Health Commissioner"],
    "data_error_registration": ["Health worker", "Sub-centre in-charge", "PHC / CHC"],
    "bank_account_mismatch": ["Health worker + Bank branch manager", "Block office + District Bank Coordinator", "State WCD / State Health Mission"],
    "application_rejected": ["Health facility verification staff", "Block WCD officer", "District Grievance Officer"],
    "portal_system_issue": ["State Help Desk", "State IT cell", "Digital India cell (Delhi)"],
}

KEY_CONTACTS_AND_PORTALS = {
    "state_portals": {
        "MMY": "1000d.gujarat.gov.in (Mobile app: Sandes via Google Play)",
        "NAMO Shree": "myScheme.gov.in and state-specific portals",
        "PMMVY": "pmsma.mohfw.gov.in (PMSMA portal)",
    },
    "district_block": "Visit Block Women & Child Development (WCD) office with scheme name and registration number; request status check and escalation for delayed benefit.",
    "helplines_note": "Gujarat Health Mission and WCD toll-free numbers: inquire at nearest PHC/CHC or Taluka office. NAMO Shree: myScheme.gov.in support email or help desk. Helpline numbers and portal URLs subject to periodic updates; verify from official district/block noticeboards or Anganwadi.",
}

# ---------------------------------------------------------------------------
# Part 5: Frequently Asked Questions
# ---------------------------------------------------------------------------

FAQS = [
    {
        "q": "Can a woman apply for multiple schemes simultaneously?",
        "a": "Yes. A woman can be enrolled in MMY (nutrition), PMMVY, NAMO Shree, KPSY, and other schemes simultaneously if she meets the eligibility of each. Benefits are complementary, not exclusive. Some schemes may have caps on total family benefit; check district notifications."
    },
    {
        "q": "What if pregnancy registration is delayed (e.g., 3rd or 4th month)?",
        "a": "You can still register and access schemes, but certain early-instalment benefits (e.g., PMMVY 1st instalment for early ANC registration) may be missed. Register as soon as possible to maximise benefits."
    },
    {
        "q": "Can unmarried pregnant women access these schemes?",
        "a": "Most schemes prioritise married women. Some (e.g., PMMVY, NAMO Shree) may require spouse's Aadhaar. Check with local health worker for district-specific unmarried mother provisions."
    },
    {
        "q": "What if the beneficiary does not have a bank account?",
        "a": "Health worker can assist in opening a zero-balance savings account at nearest nationalized bank or post-office. Many schemes support post-office savings accounts as an alternative."
    },
    {
        "q": "How long does each benefit instalment take to be credited after submission?",
        "a": "Typically 2–4 weeks after conditions are met and verified by health worker. Delays may occur during festive seasons or bank backlog; escalate if more than 4 weeks."
    },
    {
        "q": "Can a woman avail JSY if she delivers at a private facility?",
        "a": "Yes, if the private facility is empanelled under PM-JAY or JSY. Confirm with hospital administrator or district JSY nodal officer before delivery."
    },
    {
        "q": "What if the woman misses a vaccination appointment, delaying final instalment?",
        "a": "Health worker will reschedule vaccination. Once completed, final instalment will be processed. No permanent loss of benefit, but delays may occur."
    },
    {
        "q": "Is there a time limit to claim benefits after delivery?",
        "a": "Most schemes allow claims within 12–18 months post-delivery. PMMVY has a strict 90-day deadline for 2nd instalment (delivery). Check scheme-specific timelines."
    },
]

# ---------------------------------------------------------------------------
# Part 6: Implementation Guide – Health Workers & Program Managers
# ---------------------------------------------------------------------------

HEALTH_WORKER_RESPONSIBILITIES = {
    "ASHA": [
        "Identify pregnant women in community; encourage early registration",
        "Distribute scheme leaflets and registration forms",
        "Remind women of ANC/Mamta Day dates",
        "Accompany women for health facility visits if needed",
        "Collect baseline demographic data for TeCHO+ registration",
    ],
    "ANM_FHW": [
        "Register pregnancy in TeCHO+ and RCH portal on 1st ANC visit",
        "Enrol eligible women in MMY, KPSY, PMMVY, NAMO Shree",
        "Verify category eligibility (BPL, caste, income)",
        "Collect bank account details and ensure Aadhaar linkage",
        "Process instalment verification (ANC visits, delivery certificate, vaccination card)",
        "Support MMY nutrition kit distribution",
        "Escalate issues to block/district if benefit delays occur",
    ],
    "Anganwadi_Worker": [
        "Coordinate MMY enrolment and monthly kit distribution",
        "Track nutrition kit receipt and maintain registers",
        "Promote scheme awareness in community",
        "Support women in form submission for other schemes",
        "Coordinate with ANM for vaccination follow-up",
    ],
    "Block_District_Nodal_Officer": [
        "Oversee scheme implementation and fund management",
        "Verify applications and resolve eligibility disputes",
        "Monitor instalment distribution and reconciliation",
        "Support ANM/Anganwadi staff training",
        "Escalate system/portal issues to state level",
    ],
}

# ---------------------------------------------------------------------------
# Part 7: Key Performance Indicators (KPIs)
# ---------------------------------------------------------------------------

KPIS = {
    "coverage": [
        "% of eligible pregnant women registered in TeCHO+ (Target: >95%)",
        "% of registered women enrolled in ≥1 scheme (Target: >90%)",
        "% of first pregnancies enrolled in MMY (Target: >80%)",
        "% of institutions delivering institutional delivery rate (Target: >95%)",
        "% of children completing full immunisation by 18 months (Target: >90%)",
    ],
    "quality": [
        "Average time from registration to first benefit instalment (Target: <4 weeks)",
    ],
    "timeliness": [
        "% of beneficiaries receiving benefit within 4 weeks of condition fulfilment (Target: >85%)",
        "% of delayed benefit cases escalated and resolved within 30 days (Target: >90%)",
    ],
    "grievance": [
        "% of complaints received and registered (Target: 100%)",
        "Average time to resolution (Target: <30 days)",
    ],
}

# ---------------------------------------------------------------------------
# Appendix A: Glossary of Terms
# ---------------------------------------------------------------------------

GLOSSARY = {
    "ANC": "Antenatal Care (pregnancy check-ups at health facility)",
    "Aadhaar": "Unique 12-digit identity number issued by UIDAI",
    "BPL": "Below Poverty Line (officially recognized low-income household)",
    "DBT": "Direct Benefit Transfer (money sent directly to beneficiary's bank account)",
    "EWS": "Economically Weaker Sections (government-identified low-income category)",
    "FHW": "Female Health Worker (mid-level health worker at sub-centre)",
    "JSY": "Janani Suraksha Yojana (institutional delivery incentive)",
    "Mamta Card": "Pregnancy and child health card issued in several states",
    "NFSA": "National Food Security Act (entitlement to subsidized ration)",
    "OTP": "One-Time Password (verification code for online systems)",
    "PM-JAY": "Pradhan Mantri Jan Arogya Yojana (Ayushman Bharat health insurance)",
    "PMMVY": "Pradhan Mantri Matru Vandana Yojana (central maternity benefit)",
    "RCH": "Reproductive and Child Health (health monitoring system)",
    "TeCHO+": "Technology-enabled platform for tracking pregnancy and child health",
    "Taluka": "Administrative block/subdivision of district",
}

# ---------------------------------------------------------------------------
# Appendix B: Sample Enrolment Checklist for Health Workers
# ---------------------------------------------------------------------------

ENROLMENT_CHECKLIST = {
    "pregnancy_registration_anc_visit_1": [
        "Woman's name, age, Aadhaar number recorded",
        "Spouse/partner name and Aadhaar recorded (if applicable)",
        "LMP date confirmed and EDD calculated",
        "Address, phone number, and bank account details collected",
        "Category information (BPL/APL, caste, income) documented",
        "TeCHO+ registration initiated and ID provided to woman",
        "ANC/Mamta card issued",
        "Next ANC date scheduled",
    ],
    "scheme_enrolment_by_ANM": [
        "MMY eligibility verified (1st pregnancy, EWS, TeCHO+ registration)",
        "PMMVY form completed (1st child, non-employee status verified)",
        "NAMO Shree category proof collected (SC/ST/NFSA/PM-JAY)",
        "KPSY eligibility checked (BPL status, district coverage)",
        "All required documents photocopied and filed",
        "Woman given leaflets/handouts for each scheme",
        "Benefit receipt date and conditions explained orally",
        "Woman's thumb impression/signature obtained on enrolment forms",
        "Copies provided to woman; originals filed in her health record",
    ],
}

# ---------------------------------------------------------------------------
# Prompt formatting for GIVA Agent
# ---------------------------------------------------------------------------

def format_schemes_for_prompt() -> str:
    """
    Formats the scheme database and supporting sections into a single text block
    for the GIVA system prompt. Use this data to answer questions about government
    support, benefits, enrolment steps, and grievance resolution.
    """
    lines = []
    lines.append("\n\nMATERNITY SCHEMES DATABASE - COMPLETE INFORMATION")
    lines.append("=" * 60)
    lines.append("You MUST use this data to answer questions about government support, benefits, and enrolment steps.")
    lines.append("Mothers can apply for MULTIPLE schemes simultaneously if eligibility is met.")
    lines.append("Always encourage registrations within the first 6 months (Weeks 1-16 preferred).\n")

    for scheme in MATERNITY_SCHEMES:
        lines.append(f"SCHEME: {scheme['name']}")
        lines.append(f"- Objective: {scheme.get('objective', 'N/A')}")
        lines.append(f"- Benefit: {scheme.get('benefit', 'N/A')}")

        elig = scheme.get('eligibility')
        if isinstance(elig, list):
            lines.append("- Eligibility Criteria:")
            for e in elig:
                lines.append(f"  * {e}")
        elif elig:
            lines.append(f"- Eligibility Criteria: {elig}")

        docs = scheme.get('documents')
        if docs:
            lines.append("- Essential Documents:")
            for d in (docs if isinstance(docs, list) else [docs]):
                lines.append(f"  * {d}")

        if scheme.get('application_process'):
            lines.append(f"- How to Enrol: {scheme['application_process']}")

        milestones = scheme.get('milestones')
        if milestones:
            lines.append("- Payment/Benefit Milestones:")
            for m in milestones:
                lines.append(f"  * {m}")

        steps = scheme.get('enrolment_steps') or scheme.get('delivery_steps')
        if steps:
            lines.append("- Enrolment/Delivery Steps:")
            for s in steps:
                lines.append(f"  * {s}")

        if scheme.get('portal'):
            lines.append(f"- Portal: {scheme['portal']}")
        if scheme.get('payment'):
            lines.append(f"- Payment Mode: {scheme['payment']}")
        if scheme.get('timeline'):
            lines.append(f"- Timeline: {scheme['timeline']}")
        if scheme.get('kit_contents_note'):
            lines.append(f"- Kit Contents: {scheme['kit_contents_note']}")
        if scheme.get('instalment_note'):
            lines.append(f"- Instalment Note: {scheme['instalment_note']}")

        lines.append("-" * 40)

    lines.append("\nUNIVERSAL ELIGIBILITY CRITERIA (across most schemes)")
    lines.append("-" * 40)
    for k, v in UNIVERSAL_ELIGIBILITY_CRITERIA.items():
        lines.append(f"- {k}: {v}")

    lines.append("\nESSENTIAL DOCUMENTS CHECKLIST")
    lines.append("-" * 40)
    for section, items in ESSENTIAL_DOCUMENTS_CHECKLIST.items():
        lines.append(f"- {section.replace('_', ' ').title()}:")
        for i in items:
            lines.append(f"  * {i}")

    lines.append("\nENROLMENT PHASES (summary)")
    lines.append("-" * 40)
    for phase_id, phase in ENROLMENT_PHASES.items():
        lines.append(f"- {phase['title']}")
        for s in phase.get('steps', []):
            lines.append(f"  * {s}")
        if phase.get('note'):
            lines.append(f"  * {phase['note']}")

    lines.append("\nCOMPLAINT ESCALATION (Issue → First Contact → Second → Final)")
    lines.append("-" * 40)
    for issue, contacts in COMPLAINT_ESCALATION.items():
        lines.append(f"- {issue.replace('_', ' ').title()}: {' → '.join(contacts)}")

    lines.append("\nKEY PORTALS & CONTACTS")
    lines.append("-" * 40)
    for k, v in KEY_CONTACTS_AND_PORTALS.get("state_portals", {}).items():
        lines.append(f"- {k}: {v}")
    lines.append(f"- District/Block: {KEY_CONTACTS_AND_PORTALS.get('district_block', 'N/A')}")
    lines.append(f"- Note: {KEY_CONTACTS_AND_PORTALS.get('helplines_note', '')}")

    lines.append("\nFAQs (summary)")
    lines.append("-" * 40)
    for faq in FAQS[:5]:  # First 5 in prompt to keep size manageable
        lines.append(f"- Q: {faq['q']}")
        lines.append(f"  A: {faq['a'][:200]}..." if len(faq['a']) > 200 else f"  A: {faq['a']}")

    lines.append("\nGLOSSARY (key terms)")
    lines.append("-" * 40)
    for term, defn in list(GLOSSARY.items())[:12]:
        lines.append(f"- {term}: {defn}")

    lines.append("=" * 60)
    lines.append("--- END MATERNITY SCHEMES DATABASE ---")
    return "\n".join(lines)
