"""
Gujarat Skill Development Mission (GSDM) – Skill Programs Database & Utilities.
State and central skill schemes: PMKVY, JSS, NAPS, ITI/CTS, SANKALP/Kaushalya.
For use by GSDM voice agent (Saarthi) to inform youth about training and employability.
Document Version: February 2026
"""

# ---------------------------------------------------------------------------
# Part 1: GSDM Overview
# ---------------------------------------------------------------------------

GSDM_OVERVIEW = """
Gujarat Skill Development Mission (GSDM) is the apex state body that coordinates state and 
central skill schemes to improve employability of youth in Gujarat. It oversees:
- PMKVY (short term training, RPL), ITI/CTS long term training, apprenticeship promotion (NAPS),
- Jan Shikshan Sansthan (JSS) community vocational training,
- Industry-linked initiatives (e.g., SANKALP / Kaushalya) – "by the industry, for the industry".
GSDM tracks training and employment outcomes and works with Directorate of Employment & Training.
"""

# ---------------------------------------------------------------------------
# Part 2: Key Programs under/through GSDM
# ---------------------------------------------------------------------------

GSDM_KEY_PROGRAMS = [
    {
        "name": "Pradhan Mantri Kaushal Vikas Yojana (PMKVY – State component via GSDM)",
        "short_name": "PMKVY",
        "description": "Short term training (STT) and Recognition of Prior Learning (RPL) for youth across trades such as retail, IT, construction, automotive, etc., implemented through empanelled training partners in Gujarat.",
        "benefits": [
            "Free training for scheme seats",
            "Assessment and certification after course completion",
            "Placement support after course completion",
        ],
        "eligibility": [
            "Minimum age usually 18+",
            "Basic education as per trade NSQF level",
            "Aadhaar linked bank account for any stipend/benefits",
        ],
        "how_to_apply": "Visit Gujarat Skill Development Mission / skills portal; check links to short term training and notifications from GSDM. Also check central Skill India Portal for PMKVY openings in Gujarat by location and trade. Online application for short term job skill courses is available via state portal – choose course and centre and submit details digitally.",
        "trades": "Retail, IT, construction, automotive, and other NSQF-aligned trades.",
    },
    {
        "name": "Jan Shikshan Sansthan (JSS) centres in Gujarat",
        "short_name": "JSS",
        "description": "Community-based vocational training for non-literates, neo-literates and school dropouts (15–45 years), with priority for women, SC/ST/OBC and minorities in rural and low-income urban areas.",
        "benefits": [
            "Short, livelihood-oriented courses (e.g. tailoring, beauty culture, local trades)",
            "Free or very low cost",
            "Focused on immediate employability and self-employment",
        ],
        "eligibility": [
            "Age 15–45 years",
            "Non-literates, neo-literates, school dropouts",
            "Priority: women, SC/ST/OBC, minorities, rural and low-income urban areas",
        ],
        "how_to_apply": "Check central Skill India Portal for JSS openings in Gujarat by location and trade. Contact nearest JSS centre or district skill/education office for enrolment.",
        "trades": "Tailoring, beauty culture, local trades, and other livelihood-oriented skills.",
    },
    {
        "name": "National Apprenticeship Promotion Scheme (NAPS) routed through state/industry",
        "short_name": "NAPS",
        "description": "On-the-job training in industries with partial stipend support from the scheme, combining basic training and practical shop-floor experience. Helps ITI/PMKVY pass outs and other eligible youth get work experience with an apprenticeship contract and certification.",
        "benefits": [
            "Monthly stipend (shared by employer and scheme)",
            "Formal apprenticeship certificate after successful completion",
            "Work experience and industry exposure",
        ],
        "eligibility": [
            "Youth who have completed ITI or short term training (PMKVY etc.)",
            "As per employer and trade requirements",
        ],
        "how_to_apply": "Register on the Apprenticeship portal and apply for NAPS apprenticeship vacancies in Gujarat industries. After online registration, candidates are typically called for counselling, document verification and batch allocation.",
        "trades": "Various industry trades as per NAPS and employer demand.",
    },
    {
        "name": "Craftsmen Training Scheme (CTS) through Government & Private ITIs",
        "short_name": "ITI / CTS",
        "description": "Long-term ITI trades (1–2 years) in sectors like electrician, fitter, welder, COPA, etc., providing structured vocational education to create a skilled workforce and support self-employment. GSDM acts as the apex coordination body for such state skill programs.",
        "benefits": [
            "Structured vocational education (1–2 years)",
            "National Trade Certificate",
            "Pathway to employment or self-employment",
        ],
        "eligibility": [
            "As per ITI admission norms (typically Class 8/10 pass for different trades)",
            "State domicile and age as per trade",
        ],
        "how_to_apply": "Visit Gujarat Skill Development Mission / skills portal and Directorate of Employment & Training for ITI admissions and notifications. Check state portal for course and centre; submit application as per admission schedule.",
        "trades": "Electrician, fitter, welder, COPA, and other CTS trades.",
    },
    {
        "name": "Project SANKALP / Industry-led centres (State initiatives)",
        "short_name": "SANKALP / Kaushalya",
        "description": "Industry-partnered, demand-driven training centres set up 'by the industry, for the industry, in the industry,' with curriculum, training and assessments designed with employers. Industry partners maintain training records, conduct field exposure, and report progress to GSDM for each batch.",
        "benefits": [
            "Demand-driven curriculum aligned with employers",
            "Training in industry environment",
            "Better placement and employability outcomes",
        ],
        "eligibility": [
            "As per centre and trade (often aligned with PMKVY/ITI eligibility)",
            "Age and education as per programme",
        ],
        "how_to_apply": "Check GSDM and state skill portal for SANKALP/Kaushalya and industry-led centre notifications. Enrol through designated centres; document verification and batch allocation by training centre.",
        "trades": "Industry-defined trades based on local employer demand.",
    },
]

# ---------------------------------------------------------------------------
# Part 3: How individuals can avail these programs
# ---------------------------------------------------------------------------

HOW_TO_AVAIL = {
    "finding_courses": [
        "Visit the Gujarat Skill Development Mission / skills portal and check links to short term training, ITI admissions and notifications from GSDM and Directorate of Employment & Training.",
        "Check central Skill India Portal for PMKVY, JSS and apprenticeship openings in Gujarat by location and trade.",
    ],
    "eligibility_and_registration": [
        "Most short term GSDM/PMKVY courses require minimum age (usually 18+), basic education as per trade NSQF level, and Aadhaar-linked bank account for any stipend/benefits.",
        "Online application for short term job skill development courses in Gujarat is available via the state portal, where students can choose course and centre and submit details digitally.",
    ],
    "enrolment_and_training_flow": [
        "After online registration, candidates are typically called for counselling, document verification and batch allocation by the training centre.",
        "Training is delivered free (for scheme seats), followed by assessment, certification and placement assistance.",
        "GSDM and district skill authorities monitor quality and outcomes.",
    ],
    "apprenticeship": [
        "Youth who have completed ITI or short term training can register on the Apprenticeship portal and apply for NAPS apprenticeship vacancies in Gujarat industries.",
        "Apprentices get a monthly stipend (shared by employer and scheme) and formal apprenticeship certificate after successful completion.",
    ],
}

# ---------------------------------------------------------------------------
# Part 4: Key portals and references
# ---------------------------------------------------------------------------

KEY_PORTALS = [
    "Gujarat Skill Development Mission / state skills portal – short term training, ITI admissions, GSDM notifications",
    "Central Skill India Portal – PMKVY, JSS, apprenticeship openings in Gujarat by location and trade",
    "Apprenticeship portal – NAPS registration and vacancy application",
    "Directorate of Employment & Training – ITI/CTS and employment-related information",
]

# ---------------------------------------------------------------------------
# Prompt formatting for GSDM Agent (Saarthi)
# ---------------------------------------------------------------------------

def format_skills_for_prompt() -> str:
    """
    Formats the GSDM skill programs database into a single text block
    for the GSDM (Saarthi) system prompt. Use this to answer questions about
    skill training, PMKVY, JSS, NAPS, ITI/CTS, SANKALP and how to avail programs.
    """
    lines = []
    lines.append("\n\nGSDM SKILL PROGRAMS DATABASE - COMPLETE INFORMATION")
    lines.append("=" * 60)
    lines.append("You MUST use this data to answer questions about skill development, training, and employability in Gujarat.")
    lines.append("GSDM coordinates state and central skill schemes including PMKVY, JSS, NAPS, ITI/CTS and SANKALP.\n")

    lines.append("GSDM OVERVIEW")
    lines.append("-" * 40)
    lines.append(GSDM_OVERVIEW.strip())

    lines.append("\n\nKEY PROGRAMS UNDER/THROUGH GSDM")
    lines.append("-" * 40)
    for prog in GSDM_KEY_PROGRAMS:
        lines.append(f"\nPROGRAM: {prog['name']}")
        if prog.get("short_name"):
            lines.append(f"Short name: {prog['short_name']}")
        lines.append(f"Description: {prog.get('description', 'N/A')}")
        if prog.get("benefits"):
            lines.append("Benefits:")
            for b in prog["benefits"]:
                lines.append(f"  * {b}")
        if prog.get("eligibility"):
            lines.append("Eligibility:")
            for e in prog["eligibility"]:
                lines.append(f"  * {e}")
        if prog.get("how_to_apply"):
            lines.append(f"How to apply: {prog['how_to_apply']}")
        if prog.get("trades"):
            lines.append(f"Trades/Sectors: {prog['trades']}")
        lines.append("-" * 40)

    lines.append("\nHOW INDIVIDUALS CAN AVAIL THESE PROGRAMS")
    lines.append("-" * 40)
    for section, items in HOW_TO_AVAIL.items():
        lines.append(f"\n{section.replace('_', ' ').title()}:")
        for i in items:
            lines.append(f"  * {i}")

    lines.append("\nKEY PORTALS & REFERENCES")
    lines.append("-" * 40)
    for p in KEY_PORTALS:
        lines.append(f"  * {p}")

    lines.append("\n" + "=" * 60)
    lines.append("--- END GSDM SKILL PROGRAMS DATABASE ---")
    return "\n".join(lines)
