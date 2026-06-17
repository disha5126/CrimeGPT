LEGAL_REFERENCES = [
    {
        "act": "BNS 2023",
        "section": "318",
        "title": "Cheating",
        "summary": "Applies where deception or dishonest inducement causes delivery of property or wrongful gain/loss.",
        "old_reference": "IPC 420 / related cheating provisions",
        "keywords": [
            "fraud",
            "cheating",
            "deception",
            "dishonest",
            "money",
            "upi",
            "bank",
            "transaction",
            "financial fraud"
        ],
        "source_type": "public",
        "source": "Bharatiya Nyaya Sanhita, 2023"
    },
    {
        "act": "BNS 2023",
        "section": "319",
        "title": "Cheating by personation",
        "summary": "Applies where a person cheats by pretending to be another person or using a false identity.",
        "old_reference": "IPC 419 / IPC 416 related personation provisions",
        "keywords": [
            "impersonation",
            "fake identity",
            "fake bank officer",
            "pretending",
            "personation",
            "caller claimed",
            "bank representative"
        ],
        "source_type": "public",
        "source": "Bharatiya Nyaya Sanhita, 2023"
    },
    {
        "act": "Information Technology Act 2000",
        "section": "66C",
        "title": "Identity theft",
        "summary": "Applies where electronic signature, password, or unique identification features are dishonestly or fraudulently used.",
        "old_reference": "Cyber law provision",
        "keywords": [
            "otp",
            "password",
            "pin",
            "upi pin",
            "identity theft",
            "credentials",
            "login",
            "unauthorized access"
        ],
        "source_type": "public",
        "source": "Information Technology Act, 2000"
    },
    {
        "act": "Information Technology Act 2000",
        "section": "66D",
        "title": "Cheating by personation using computer resource",
        "summary": "Applies where cheating by personation is done using a communication device or computer resource.",
        "old_reference": "Cyber cheating provision",
        "keywords": [
            "online fraud",
            "upi fraud",
            "phone call",
            "mobile phone",
            "computer resource",
            "communication device",
            "fake bank call",
            "digital fraud"
        ],
        "source_type": "public",
        "source": "Information Technology Act, 2000"
    },
    {
        "act": "BSA 2023",
        "section": "63",
        "title": "Electronic evidence reference",
        "summary": "Used for officer review where electronic records/screenshots/digital files need evidentiary handling and certification.",
        "old_reference": "Indian Evidence Act 65B reference",
        "keywords": [
            "screenshot",
            "electronic evidence",
            "digital evidence",
            "call recording",
            "chat",
            "whatsapp",
            "file",
            "mobile",
            "transaction screenshot"
        ],
        "source_type": "public",
        "source": "Bharatiya Sakshya Adhiniyam, 2023"
    },
    {
        "act": "BNSS 2023",
        "section": "Procedural reference",
        "title": "Investigation / remand / custody procedure",
        "summary": "Used for officer review when generating procedural documents such as remand request, custody letter, seizure records, and investigation diary.",
        "old_reference": "CrPC procedural reference",
        "keywords": [
            "remand",
            "custody",
            "arrest",
            "investigation",
            "case diary",
            "seizure",
            "court custody",
            "police custody"
        ],
        "source_type": "public",
        "source": "Bharatiya Nagarik Suraksha Sanhita, 2023"
    }
]


CASE_LAW_REFERENCES = [
    {
        "case_name": "Mock Cyber Fraud Banking Impersonation Case",
        "principle": "Where the accused impersonates a bank official using phone or digital communication, cheating by personation and cyber fraud provisions may require officer review.",
        "keywords": [
            "fake bank",
            "bank officer",
            "phone call",
            "upi",
            "impersonation",
            "cyber fraud"
        ],
        "source_type": "mocked_for_mvp",
        "source": "Mocked case law dataset for prototype demo"
    },
    {
        "case_name": "Mock Electronic Screenshot Evidence Case",
        "principle": "Screenshots, transaction records, call recordings, and chat records should be treated as electronic evidence and verified with proper certification and source tracing.",
        "keywords": [
            "screenshot",
            "transaction",
            "digital evidence",
            "electronic evidence",
            "chat",
            "call recording"
        ],
        "source_type": "mocked_for_mvp",
        "source": "Mocked case law dataset for prototype demo"
    },
    {
        "case_name": "Mock UPI Transaction Traceability Case",
        "principle": "UPI transaction ID, beneficiary account details, bank logs, device identifiers, and IP logs may be required to trace digital financial fraud.",
        "keywords": [
            "upi",
            "transaction id",
            "beneficiary",
            "bank logs",
            "payment gateway",
            "financial fraud"
        ],
        "source_type": "mocked_for_mvp",
        "source": "Mocked case law dataset for prototype demo"
    }
]


def calculate_score(text, keywords):
    score = 0
    matched_keywords = []

    text = text.lower()

    for keyword in keywords:
        if keyword.lower() in text:
            score += 1
            matched_keywords.append(keyword)

    return score, matched_keywords


def match_legal_references(case_text, max_results=6):
    matched_refs = []

    for ref in LEGAL_REFERENCES:
        score, matched_keywords = calculate_score(
            case_text,
            ref["keywords"]
        )

        if score > 0:
            matched_refs.append({
                **ref,
                "score": score,
                "matched_keywords": matched_keywords
            })

    matched_refs.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    return matched_refs[:max_results]


def match_case_laws(case_text, max_results=3):
    matched_cases = []

    for case in CASE_LAW_REFERENCES:
        score, matched_keywords = calculate_score(
            case_text,
            case["keywords"]
        )

        if score > 0:
            matched_cases.append({
                **case,
                "score": score,
                "matched_keywords": matched_keywords
            })

    matched_cases.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    return matched_cases[:max_results]


def format_legal_context(legal_refs, case_laws):
    context = ""

    context += "LEGAL SECTION REFERENCES:\n"

    for ref in legal_refs:
        context += f"""
Act: {ref["act"]}
Section: {ref["section"]}
Title: {ref["title"]}
Summary: {ref["summary"]}
Old/Cross Reference: {ref["old_reference"]}
Source Type: {ref["source_type"]}
Source: {ref["source"]}
Matched Keywords: {", ".join(ref["matched_keywords"])}
---
"""

    context += "\nCASE LAW / JUDGMENT REFERENCES:\n"

    for case in case_laws:
        context += f"""
Case/Judgment Name: {case["case_name"]}
Principle: {case["principle"]}
Source Type: {case["source_type"]}
Source: {case["source"]}
Matched Keywords: {", ".join(case["matched_keywords"])}
---
"""

    return context