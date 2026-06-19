from legal_knowledge import (
    match_legal_references,
    match_case_laws,
    format_legal_context
)
from sqlalchemy import or_
import os
import google.generativeai as genai
from datetime import datetime
from dotenv import load_dotenv
from flask import request, jsonify, send_file, redirect
from werkzeug.utils import secure_filename

from storage_utils import (
    storage_enabled,
    upload_file_to_storage,
    upload_bytes_to_storage,
    update_bytes_in_storage,
    download_from_storage,
    create_signed_file_url
)

from models import (
    db,
    Officer,
    Post,
    Case,
    CaseAccess,
    Person,
    Statement,
    Evidence,
    CaseDiary,
    AISummary,
    ConsistencyReport,
    Document,
    DocumentVersion
)

load_dotenv()

genai.configure(
    api_key=os.getenv("GEMINI_API_KEY")
)

def add_diary_event(case_id, event):
    diary_entry = CaseDiary(
        case_id=case_id,
        event=event
    )

    db.session.add(diary_entry)
    db.session.commit()

UPLOAD_FOLDER = "uploads"

def officer_has_case_access(officer_id, case_id):

    officer = Officer.query.get(officer_id)
    case = Case.query.get(case_id)

    if not officer or not case:
        return False

    # Creator always has access
    if case.created_by == officer_id:
        return True

    # Everyone can access
    if case.access_type == "All Officers":
        return True

    # Specific officer access
    if case.access_type == "Specific Officers":
        access = CaseAccess.query.filter_by(
            case_id=case_id,
            officer_id=officer_id
        ).first()

        if access:
            return True

    # Rank based access
    if case.access_type == "Rank Based":
        if case.minimum_post_id and officer.post_id >= case.minimum_post_id:
            return True

    return False

def get_language_instruction(language):
    allowed_languages = ["English", "Hindi", "Gujarati"]

    if language not in allowed_languages:
        language = "English"

    return language

def register_routes(app):

    @app.route("/", methods=["GET"])
    def home():
        return jsonify({
            "success": True,
            "message": "CrimeGPT backend is running"
        })

    @app.route("/login", methods=["POST"])
    def login():

        data = request.get_json()

        officer_id = data.get("officer_id")
        password = data.get("password")

        officer = Officer.query.filter_by(
            officer_id=officer_id
        ).first()

        if officer and officer.password == password:

            return jsonify({
                "success": True,
                "officer_id": officer.officer_id,
                "name": officer.name,
                "post_id": officer.post_id
            })

        return jsonify({
            "success": False,
            "message": "Invalid credentials"
        }), 401


    @app.route("/create-case", methods=["POST"])
    def create_case():

        data = request.get_json()

        case_name = data.get("case_name")
        officer_id = data.get("officer_id")

        new_case = Case(
            case_name=case_name,
            created_by=officer_id
        )

        db.session.add(new_case)
        db.session.commit()

        add_diary_event(
            new_case.case_id,
            f"Case created by Officer ID {officer_id}"
        )

        return jsonify({
            "success": True,
            "case_id": new_case.case_id,
            "case_name": new_case.case_name,
            "status": new_case.status
        })
    
    @app.route("/set-case-access", methods=["POST"])
    def set_case_access():

        data = request.get_json()

        case_id = data.get("case_id")
        access_type = data.get("access_type")

        case = Case.query.get(case_id)

        if not case:
            return jsonify({
                "success": False,
                "message": "Case not found"
            }), 404

        case.access_type = access_type

        # Reset rank access by default
        case.minimum_post_id = None

        # Remove old officer access entries
        CaseAccess.query.filter_by(
            case_id=case_id
        ).delete()

        # Specific Officers
        if access_type == "Specific Officers":

            officer_ids = data.get("officers", [])

            for officer_id in officer_ids:

                officer = Officer.query.get(officer_id)

                if officer:

                    access = CaseAccess(
                        case_id=case_id,
                        officer_id=officer_id
                    )

                    db.session.add(access)

        # Rank Based
        elif access_type == "Rank Based":

            minimum_post_id = data.get(
                "minimum_post_id"
            )

            case.minimum_post_id = minimum_post_id

        db.session.commit()

        add_diary_event(
            case_id,
            f"Case access updated to {access_type}"
        )

        return jsonify({
            "success": True,
            "message": "Access updated successfully"
        })
    
    @app.route("/add-person", methods=["POST"])
    def add_person():

        data = request.get_json()

        case_id = data.get("case_id")
        name = data.get("name")
        role = data.get("role")

        # Check if case exists
        case = Case.query.get(case_id)

        if not case:
            return jsonify({
                "success": False,
                "message": "Case not found"
            }), 404

         # Validation check
        if not name or not role:
            return jsonify({
                "success": False,
                "message": "Name and role are required"
            }), 400

        new_person = Person(
            case_id=case_id,
            name=name,
            role=role
        )

        db.session.add(new_person)
        db.session.commit()

        add_diary_event(
            case_id,
            f"{role} added: {name}"
        )

        return jsonify({
            "success": True,
            "person_id": new_person.person_id,
            "name": new_person.name,
            "role": new_person.role
        })
    
    @app.route("/add-statement", methods=["POST"])
    def add_statement():

        data = request.get_json()

        person_id = data.get("person_id")
        recorded_by = data.get("recorded_by")
        source = data.get("source")
        content = data.get("content")
        description = data.get("description")
        file_path = data.get("file_path")

        person = Person.query.get(person_id)

        if not person:
            return jsonify({
                "success": False,
                "message": "Person not found"
            }), 404

        officer = Officer.query.get(recorded_by)

        if not officer:
            return jsonify({
                "success": False,
                "message": "Officer not found"
            }), 404

        allowed_sources = [
            "text",
            "voice",
            "image",
            "file"
        ]

        if source not in allowed_sources:
            return jsonify({
                "success": False,
                "message": "Invalid source"
            }), 400

        new_statement = Statement(
            person_id=person_id,
            recorded_by=recorded_by,
            source=source,
            content=content,
            description=description,
            file_path=file_path
        )

        db.session.add(new_statement)
        db.session.commit()

        add_diary_event(
            person.case_id,
            f"Statement added for Person ID {person_id} by Officer ID {recorded_by}"
        )

        return jsonify({
            "success": True,
            "statement_id": new_statement.statement_id
        })
    
    @app.route("/add-evidence", methods=["POST"])
    def add_evidence():

        data = request.get_json()

        case_id = data.get("case_id")
        uploaded_by = data.get("uploaded_by")
        source = data.get("source")
        evidence_type = data.get("evidence_type")
        description = data.get("description")
        file_path = data.get("file_path")

        # Check case exists
        case = Case.query.get(case_id)

        if not case:
            return jsonify({
                "success": False,
                "message": "Case not found"
            }), 404

        # Check officer exists
        officer = Officer.query.get(uploaded_by)

        if not officer:
            return jsonify({
                "success": False,
                "message": "Officer not found"
            }), 404

        # Validation
        if not source or not evidence_type:
            return jsonify({
                "success": False,
                "message": "Source and evidence type required"
            }), 400

        new_evidence = Evidence(
            case_id=case_id,
            uploaded_by=uploaded_by,
            source=source,
            evidence_type=evidence_type,
            description=description,
            file_path=file_path
        )

        db.session.add(new_evidence)
        db.session.commit()

        add_diary_event(
            case_id,
            f"Evidence added: {evidence_type} from {source}"
        )

        return jsonify({
            "success": True,
            "evidence_id": new_evidence.evidence_id
        })
    
    @app.route("/case-diary/<int:case_id>", methods=["GET"])
    def get_case_diary(case_id):

        entries = CaseDiary.query.filter_by(
            case_id=case_id
        ).order_by(
            CaseDiary.timestamp.desc()
        ).all()

        diary_list = []

        for entry in entries:
            diary_list.append({
                "diary_id": entry.diary_id,
                "case_id": entry.case_id,
                "event": entry.event,
                "timestamp": str(entry.timestamp)
            })

        return jsonify({
            "success": True,
            "case_id": case_id,
            "diary": diary_list
        })

    @app.route("/get-case-full-view/<int:case_id>", methods=["GET"])
    def get_case_full_view(case_id):

        case = Case.query.get(case_id)

        if not case:
            return jsonify({
                "success": False,
                "message": "Case not found"
            }), 404

        # --------------------------
        # CASE ACCESS DETAILS
        # --------------------------

        access_details = {
            "access_type": case.access_type,
            "minimum_post_id": case.minimum_post_id,
            "minimum_post_name": None,
            "specific_officers": []
        }

        if case.access_type == "Rank Based" and case.minimum_post_id:
            post = Post.query.get(case.minimum_post_id)

            if post:
                access_details["minimum_post_name"] = post.post_name

        if case.access_type == "Specific Officers":
            access_rows = CaseAccess.query.filter_by(
                case_id=case_id
            ).all()

            for access in access_rows:
                officer = Officer.query.get(access.officer_id)

                if officer:
                    access_details["specific_officers"].append({
                        "officer_id": officer.officer_id,
                        "name": officer.name,
                        "post_id": officer.post_id
                    })

        # --------------------------
        # PEOPLE + STATEMENTS
        # --------------------------

        people = Person.query.filter_by(
            case_id=case_id
        ).all()

        people_list = []

        for person in people:

            statements = Statement.query.filter_by(
                person_id=person.person_id
            ).all()

            statement_list = []

            for statement in statements:
                statement_list.append({
                    "statement_id": statement.statement_id,
                    "recorded_by": statement.recorded_by,
                    "source": statement.source,
                    "content": statement.content,
                    "file_path": statement.file_path,
                    "description": statement.description,
                    "created_at": str(statement.created_at)
                })

            people_list.append({
                "person_id": person.person_id,
                "name": person.name,
                "role": person.role,
                "statements": statement_list
            })

        # --------------------------
        # EVIDENCE
        # --------------------------

        evidence_rows = Evidence.query.filter_by(
            case_id=case_id
        ).all()

        evidence_list = []

        for evidence in evidence_rows:
            evidence_list.append({
                "evidence_id": evidence.evidence_id,
                "uploaded_by": evidence.uploaded_by,
                "source": evidence.source,
                "evidence_type": evidence.evidence_type,
                "description": evidence.description,
                "file_path": evidence.file_path,
                "uploaded_at": str(evidence.uploaded_at)
            })

        # --------------------------
        # CASE DIARY
        # --------------------------

        diary_rows = CaseDiary.query.filter_by(
            case_id=case_id
        ).order_by(
            CaseDiary.timestamp.asc()
        ).all()

        diary_list = []

        for entry in diary_rows:
            diary_list.append({
                "diary_id": entry.diary_id,
                "event": entry.event,
                "timestamp": str(entry.timestamp)
            })

        # --------------------------
        # FINAL RESPONSE
        # --------------------------

        document_rows = Document.query.filter_by(
            case_id=case_id
        ).all()

        document_list = []

        for document in document_rows:
            document_list.append({
                "document_id": document.document_id,
                "generated_by": document.generated_by,
                "document_type": document.document_type,
                "file_path": document.file_path,
                "generated_at": str(document.generated_at)
            })

        ai_summary_rows = AISummary.query.filter_by(
            case_id=case_id
        ).order_by(
            AISummary.generated_at.desc()
        ).all()

        ai_summary_list = []

        for summary in ai_summary_rows:
            ai_summary_list.append({
                "summary_id": summary.summary_id,
                "summary_text": summary.summary_text,
                "legal_sections": summary.legal_sections,
                "generated_at": str(summary.generated_at)
            })

        consistency_rows = ConsistencyReport.query.filter_by(
            case_id=case_id
        ).order_by(
            ConsistencyReport.generated_at.desc()
        ).all()

        consistency_report_list = []

        for report in consistency_rows:
            consistency_report_list.append({
                "report_id": report.report_id,
                "matches": report.matches,
                "contradictions": report.contradictions,
                "generated_at": str(report.generated_at)
            })

            return jsonify({
                "success": True,
                "case": {
                    "case_id": case.case_id,
                    "case_name": case.case_name,
                    "created_by": case.created_by,
                    "status": case.status,
                    "created_at": str(case.created_at)
                },
                "access": access_details,
                "people": people_list,
                "evidence": evidence_list,
                "case_diary": diary_list,
                "documents": document_list,
                "ai_summaries": ai_summary_list,
                "consistency_reports": consistency_report_list
            })


    @app.route("/generate-ai-summary/<int:case_id>", methods=["POST"])
    def generate_ai_summary(case_id):

        case = Case.query.get(case_id)

        if not case:
            return jsonify({
                "success": False,
                "message": "Case not found"
            }), 404

        data = request.get_json(silent=True) or {}

        language = data.get("language", "English")

        language = get_language_instruction(language)

        people = Person.query.filter_by(
            case_id=case_id
        ).all()

        evidence_rows = Evidence.query.filter_by(
            case_id=case_id
        ).all()

        statements_text = ""

        for person in people:
            statements = Statement.query.filter_by(
                person_id=person.person_id
            ).all()

            for statement in statements:
                statements_text += f"""
                Person: {person.name}
                Role: {person.role}
                Statement: {statement.content}
                Description: {statement.description}
                File Path: {statement.file_path}
                ---
                """

        evidence_text = ""

        for evidence in evidence_rows:
            evidence_text += f"""
            Evidence Type: {evidence.evidence_type}
            Source: {evidence.source}
            Description: {evidence.description}
            File Path: {evidence.file_path}
            ---
            """

        # -------------------------------------------------
        # LEGAL KNOWLEDGE BASE MATCHING
        # -------------------------------------------------

        case_text_for_legal_search = f"""
            Case Name:
            {case.case_name}

            Statements:
            {statements_text}

            Evidence:
            {evidence_text}
            """

        matched_legal_refs = match_legal_references(
            case_text_for_legal_search
        )

        matched_case_laws = match_case_laws(
            case_text_for_legal_search
        )

        legal_context = format_legal_context(
            matched_legal_refs,
            matched_case_laws
        )

        # -------------------------------------------------
        # AI PROMPT WITH GROUNDED LEGAL CONTEXT
        # -------------------------------------------------

        prompt = f"""
        You are CrimeGPT, an AI assistant for police case documentation and legal research support.

        Analyze the following case information and generate a structured police investigation summary.

        IMPORTANT RULES:
        - Do not claim guilt.
        - Do not make final legal decisions.
        - Legal sections and judgments are suggestions for officer review only.
        - Use ONLY the legal references provided in the LEGAL REFERENCE CONTEXT.
        - Do not invent legal sections, judgments, or case laws outside the provided context.
        - If the provided legal context is insufficient, clearly say that officer/legal advisor review is required.
        - Keep the language professional and clear.
        - Generate the final answer in {language}.
        - Keep legal section numbers, act names, and case law names in English where needed for clarity.

        Case Name:
        {case.case_name}

        Statements:
        {statements_text}

        Evidence:
        {evidence_text}

        LEGAL REFERENCE CONTEXT:
        {legal_context}

        Generate output in this exact structure:

        1. Case Summary:
        2. Possible Crime Type:
        3. Key People Involved:
        4. Key Evidence:
        5. Suggested Legal Sections for Officer Review:
        6. Relevant Case Laws/Judgments for Officer Review:
        7. Investigation Checklist:
        8. Missing Information:
        9. Legal Caution:
        """

        model = genai.GenerativeModel("gemini-3.5-flash")

        response = model.generate_content(prompt)

        summary_text = response.text

        ai_summary = AISummary(
            case_id=case_id,
            summary_text=summary_text,
            legal_sections=legal_context
        )

        db.session.add(ai_summary)
        db.session.commit()

        add_diary_event(
            case_id,
            "AI case summary generated using legal knowledge base"
        )

        return jsonify({
            "success": True,
            "case_id": case_id,
            "summary": summary_text,
            "summary_id": ai_summary.summary_id,
            "legal_references_used": matched_legal_refs,
            "case_laws_used": matched_case_laws,
            "language": language
        })
    
    @app.route("/consistency-check/<int:case_id>", methods=["POST"])
    def consistency_check(case_id):

        case = Case.query.get(case_id)

        if not case:
            return jsonify({
                "success": False,
                "message": "Case not found"
            }), 404

        people = Person.query.filter_by(
            case_id=case_id
        ).all()

        evidence_rows = Evidence.query.filter_by(
            case_id=case_id
        ).all()

        statements_text = ""

        for person in people:
            statements = Statement.query.filter_by(
                person_id=person.person_id
            ).all()

            for statement in statements:
                statements_text += f"""
                Statement ID: {statement.statement_id}
                Person ID: {person.person_id}
                Person Name: {person.name}
                Person Role: {person.role}
                Statement Source: {statement.source}
                Statement Content: {statement.content}
                Statement Description: {statement.description}
                Statement File Path: {statement.file_path}
                Recorded By Officer ID: {statement.recorded_by}
                Created At: {statement.created_at}
                ---
                """

        evidence_text = ""

        for evidence in evidence_rows:
            evidence_text += f"""
            Evidence ID: {evidence.evidence_id}
            Evidence Type: {evidence.evidence_type}
            Evidence Source: {evidence.source}
            Evidence Description: {evidence.description}
            Evidence File Path: {evidence.file_path}
            Uploaded By Officer ID: {evidence.uploaded_by}
            Uploaded At: {evidence.uploaded_at}
            ---
            """

        if not statements_text:
            return jsonify({
                "success": False,
                "message": "No statements found for this case"
            }), 400

        if not evidence_text:
            return jsonify({
                "success": False,
                "message": "No evidence found for this case"
            }), 400

        # -------------------------------------------------
        # LEGAL KNOWLEDGE CONTEXT FOR PROCEDURAL SUPPORT
        # -------------------------------------------------

        case_text_for_legal_search = f"""
        Case Name:
        {case.case_name}

        Statements:
        {statements_text}

        Evidence:
        {evidence_text}
        """

        matched_legal_refs = match_legal_references(
            case_text_for_legal_search
        )

        matched_case_laws = match_case_laws(
            case_text_for_legal_search
        )

        legal_context = format_legal_context(
            matched_legal_refs,
            matched_case_laws
        )

        # -------------------------------------------------
        # AI CONSISTENCY CHECK PROMPT
        # -------------------------------------------------

        prompt = f"""
        You are CrimeGPT, an AI assistant for police investigation support.

        Compare the statements and evidence below.

        Your main task is to check consistency between:
        - recorded statements
        - uploaded evidence metadata/files
        - descriptions
        - timelines
        - people involved
        - sources

        IMPORTANT RULES:
        - Do not declare anyone guilty.
        - Do not make final legal conclusions.
        - Only flag possible matches, contradictions, missing evidence, and follow-up points for officer review.
        - Clearly mention Statement IDs and Evidence IDs wherever possible.
        - Do not invent facts that are not present in the statements or evidence.
        - If evidence is weak, incomplete, metadata-only, or file path is missing, clearly say so.
        - Use the legal reference context only for procedural/legal caution, not to force contradictions.
        - Keep the language professional and clear.

        Case Name:
        {case.case_name}

        Statements:
        {statements_text}

        Evidence:
        {evidence_text}

        LEGAL / PROCEDURAL REFERENCE CONTEXT:
        {legal_context}

        Generate output in this exact structure:

        1. Matching Points:
        - Mention which Statement ID matches which Evidence ID.
        - Explain the match briefly.

        2. Possible Contradictions:
        - Mention conflicting details, if any.
        - Mention Statement IDs and Evidence IDs wherever possible.
        - If no contradiction is found, say "No clear contradiction found from available data."

        3. Missing Evidence:
        - List evidence needed to support or verify the statements.
        - Mention whether file upload, transaction ID, call record, screenshot, medical record, seizure receipt, or officer verification is needed.

        4. Follow-up Questions for Officer:
        - Give practical investigation questions based on gaps in the case data.

        5. Evidence Reliability Notes:
        - Mention whether each key evidence item is direct, indirect, metadata-only, uploaded file, screenshot, statement-only, or pending verification.

        6. Legal / Procedural Caution:
        - Use only the provided legal/procedural context.
        - Mention any BNS/BNSS/BSA/IT Act related caution only for officer/legal advisor review.
        - Do not invent legal sections or judgments outside the provided context.

        7. Overall Consistency Level:
        - Choose one: High / Medium / Low / Insufficient Data.
        - Give a short reason.
        """

        model = genai.GenerativeModel("gemini-3.5-flash")

        response = model.generate_content(prompt)

        report_text = response.text

        consistency_report = ConsistencyReport(
            case_id=case_id,
            matches=report_text,
            contradictions="Included in full consistency report"
        )

        db.session.add(consistency_report)
        db.session.commit()

        add_diary_event(
            case_id,
            "AI consistency check generated with statement/evidence traceability"
        )

        return jsonify({
            "success": True,
            "case_id": case_id,
            "report_id": consistency_report.report_id,
            "consistency_report": report_text,
            "legal_references_used": matched_legal_refs,
            "case_laws_used": matched_case_laws
        })
    
    @app.route("/generate-document/<int:case_id>", methods=["POST"])
    def generate_document(case_id):

        data = request.get_json()

        language = data.get("language", "English")

        language = get_language_instruction(language)

        generated_by = data.get("generated_by")
        document_type = data.get("document_type")

        allowed_document_types = [
            "Medical Treatment Letter",
            "Remand Request Letter",
            "Seizure Receipt",
            "Court Custody Letter",
            "Purvani Chargesheet",
            "Accused Panchanama",
            "Accused Face Identification Form"
        ]

        if not document_type:
            document_type = "Medical Treatment Letter"

        if document_type not in allowed_document_types:
            return jsonify({
                "success": False,
                "message": "Invalid document type",
                "allowed_document_types": allowed_document_types
            }), 400

        if not document_type:
            document_type = "Case Brief"

        case = Case.query.get(case_id)

        if not case:
            return jsonify({
                "success": False,
                "message": "Case not found"
            }), 404

        officer = Officer.query.get(generated_by)

        if not officer:
            return jsonify({
                "success": False,
                "message": "Officer not found"
            }), 404

        people = Person.query.filter_by(
            case_id=case_id
        ).all()

        evidence_rows = Evidence.query.filter_by(
            case_id=case_id
        ).all()

        statements_text = ""

        for person in people:
            statements = Statement.query.filter_by(
                person_id=person.person_id
            ).all()

            for statement in statements:
                statements_text += f"""
                Person Name: {person.name}
                Role: {person.role}
                Statement: {statement.content}
                Description: {statement.description}
                ---
                """

        evidence_text = ""

        for evidence in evidence_rows:
            evidence_text += f"""
            Evidence Type: {evidence.evidence_type}
            Source: {evidence.source}
            Description: {evidence.description}
            File Path: {evidence.file_path}
            ---
            """

        prompt = f"""
        You are CrimeGPT, an AI assistant for Indian police documentation.

        Generate the requested police document using the shared case data pool.

        IMPORTANT RULES:
        - Do not declare anyone guilty.
        - Do not invent facts that are not present in the case data.
        - Use professional police documentation language.
        - Keep the format clear and official.
        - Legal suggestions are only for officer review.
        - The document should follow Indian criminal procedure style under BNS/BNSS/BSA context where relevant.
        - If information is missing, mark it as [To be filled by officer].
        - Generate the final document in {language}.
        - Keep official law names, legal section numbers, and act names in English where needed.

        Document Type:
        {document_type}

        Case Name:
        {case.case_name}

        Generated By:
        Officer ID: {officer.officer_id}
        Officer Name: {officer.name}

        Statements:
        {statements_text}

        Evidence:
        {evidence_text}

        Generate the document with:
        1. Document Title
        2. Case Details
        3. Officer Details
        4. Relevant Persons
        5. Incident Summary
        6. Evidence/Items/Medical/Custody Details as applicable to the document type
        7. Required Action / Request
        8. Officer Signature Block
        """

        # Use the same Gemini model name that worked for your summary route
        model = genai.GenerativeModel("gemini-3.5-flash")

        response = model.generate_content(prompt)

        document_text = response.text

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        safe_document_type = document_type.replace(" ", "_").lower()

        filename = f"case_{case_id}_{safe_document_type}_{timestamp}.txt"

        if storage_enabled():
            file_path = f"cases/case_{case_id}/documents/{filename}"

            upload_bytes_to_storage(
                document_text.encode("utf-8"),
                file_path,
                "text/plain; charset=utf-8"
            )

        else:
            os.makedirs("generated_documents", exist_ok=True)

            file_path = os.path.join(
                "generated_documents",
                filename
            )

        with open(file_path, "w", encoding="utf-8") as file:
            file.write(document_text)

        new_document = Document(
            case_id=case_id,
            generated_by=generated_by,
            document_type=document_type,
            file_path=file_path
        )

        db.session.add(new_document)
        db.session.commit()

        add_diary_event(
            case_id,
            f"{document_type} generated"
        )

        return jsonify({
            "success": True,
            "case_id": case_id,
            "document_id": new_document.document_id,
            "document_type": document_type,
            "file_path": file_path,
            "language": language,
            "document_text": document_text
        })
    
    @app.route("/my-cases/<int:officer_id>", methods=["GET"])
    def my_cases(officer_id):

        officer = Officer.query.get(officer_id)

        if not officer:
            return jsonify({
                "success": False,
                "message": "Officer not found"
            }), 404

        all_cases = Case.query.order_by(
            Case.created_at.desc()
        ).all()

        accessible_cases = []

        for case in all_cases:

            has_access = False

            # Creator should always see their own case
            if case.created_by == officer_id:
                has_access = True

            # Access type: All Officers
            elif case.access_type == "All Officers":
                has_access = True

            # Access type: Specific Officers
            elif case.access_type == "Specific Officers":
                access = CaseAccess.query.filter_by(
                    case_id=case.case_id,
                    officer_id=officer_id
                ).first()

                if access:
                    has_access = True

            # Access type: Rank Based
            elif case.access_type == "Rank Based":
                if case.minimum_post_id and officer.post_id >= case.minimum_post_id:
                    has_access = True

            if has_access:
                accessible_cases.append({
                    "case_id": case.case_id,
                    "case_name": case.case_name,
                    "created_by": case.created_by,
                    "status": case.status,
                    "access_type": case.access_type,
                    "minimum_post_id": case.minimum_post_id,
                    "created_at": str(case.created_at)
                })
            
            return jsonify({
                "success": True,
                "officer_id": officer.officer_id,
                "officer_name": officer.name,
                "post_id": officer.post_id,
                "cases": accessible_cases
            })

    @app.route("/upload-evidence-file", methods=["POST"])
    def upload_evidence_file():

        case_id = request.form.get("case_id")
        uploaded_by = request.form.get("uploaded_by")
        source = request.form.get("source")
        evidence_type = request.form.get("evidence_type")
        description = request.form.get("description")

        if not case_id or not uploaded_by:
            return jsonify({
                "success": False,
                "message": "case_id and uploaded_by are required"
            }), 400

        case_id = int(case_id)
        uploaded_by = int(uploaded_by)

        case = Case.query.get(case_id)

        if not case:
            return jsonify({
                "success": False,
                "message": "Case not found"
            }), 404

        officer = Officer.query.get(uploaded_by)

        if not officer:
            return jsonify({
                "success": False,
                "message": "Officer not found"
            }), 404

        if "file" not in request.files:
            return jsonify({
                "success": False,
                "message": "No file uploaded"
            }), 400

        file = request.files["file"]

        if file.filename == "":
            return jsonify({
                "success": False,
                "message": "Empty file name"
            }), 400

        filename = secure_filename(file.filename)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        final_filename = f"{timestamp}_{filename}"

        if storage_enabled():
            file_path = f"cases/case_{case_id}/evidence/{final_filename}"

            upload_file_to_storage(
                file,
                file_path
            )

        else:
            folder_path = os.path.join(
                "uploads",
                "cases",
                f"case_{case_id}",
                "evidence"
            )

            os.makedirs(folder_path, exist_ok=True)

            file_path = os.path.join(folder_path, final_filename)

            file.save(file_path)

        new_evidence = Evidence(
            case_id=case_id,
            uploaded_by=uploaded_by,
            source=source,
            evidence_type=evidence_type,
            description=description,
            file_path=file_path
        )

        db.session.add(new_evidence)
        db.session.commit()

        add_diary_event(
            case_id,
            f"Evidence file uploaded: {evidence_type}"
        )

        return jsonify({
            "success": True,
            "message": "Evidence file uploaded successfully",
            "evidence_id": new_evidence.evidence_id,
            "file_path": file_path
        })

    @app.route("/upload-statement-file", methods=["POST"])
    def upload_statement_file():

        person_id = request.form.get("person_id")
        recorded_by = request.form.get("recorded_by")
        source = request.form.get("source")
        content = request.form.get("content")
        description = request.form.get("description")

        if not person_id or not recorded_by:
            return jsonify({
                "success": False,
                "message": "person_id and recorded_by are required"
            }), 400

        person_id = int(person_id)
        recorded_by = int(recorded_by)

        person = Person.query.get(person_id)

        if not person:
            return jsonify({
                "success": False,
                "message": "Person not found"
            }), 404

        officer = Officer.query.get(recorded_by)

        if not officer:
            return jsonify({
                "success": False,
                "message": "Officer not found"
            }), 404

        if "file" not in request.files:
            return jsonify({
                "success": False,
                "message": "No file uploaded"
            }), 400

        file = request.files["file"]

        if file.filename == "":
            return jsonify({
                "success": False,
                "message": "Empty file name"
            }), 400

        filename = secure_filename(file.filename)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        final_filename = f"{timestamp}_{filename}"

        if storage_enabled():
            file_path = f"cases/case_{person.case_id}/statements/{final_filename}"

            upload_file_to_storage(
                file,
                file_path
            )

        else:
            folder_path = os.path.join(
                "uploads",
                "cases",
                f"case_{person.case_id}",
                "statements"
            )

            os.makedirs(folder_path, exist_ok=True)

            file_path = os.path.join(folder_path, final_filename)

            file.save(file_path)

            if not content:
                content = f"Statement uploaded as file: {filename}"

            if not source:
                source = "file"

        new_statement = Statement(
            person_id=person_id,
            recorded_by=recorded_by,
            source=source,
            content=content,
            description=description,
            file_path=file_path
        )

        db.session.add(new_statement)
        db.session.commit()

        add_diary_event(
            person.case_id,
            f"Statement file uploaded for Person ID {person_id}"
        )

        return jsonify({
            "success": True,
            "message": "Statement file uploaded successfully",
            "statement_id": new_statement.statement_id,
            "file_path": file_path
        })
    
    
    @app.route("/evidence-file/<int:evidence_id>", methods=["GET"])
    def get_evidence_file(evidence_id):

        officer_id = request.args.get("officer_id")

        if not officer_id:
            return jsonify({
                "success": False,
                "message": "officer_id is required"
            }), 400

        officer_id = int(officer_id)

        evidence = Evidence.query.get(evidence_id)

        if not evidence.file_path:
            return jsonify({
                "success": False,
                "message": "File path not found"
            }), 404

        if storage_enabled() and evidence.file_path.startswith("cases/"):
            signed_url = create_signed_file_url(evidence.file_path)

        if not signed_url:
            return jsonify({
                "success": False,
                "message": "Could not generate signed file URL"
            }), 500

        return redirect(signed_url)

        if not os.path.exists(evidence.file_path):
            return jsonify({
                "success": False,
                "message": "File not found on server"
            }), 404

        return send_file(
            evidence.file_path,
            as_attachment=False
        )
    
    @app.route("/statement-file/<int:statement_id>", methods=["GET"])
    def get_statement_file(statement_id):

        officer_id = request.args.get("officer_id")

        if not officer_id:
            return jsonify({
                "success": False,
                "message": "officer_id is required"
            }), 400

        officer_id = int(officer_id)

        statement = Statement.query.get(statement_id)

        if not statement.file_path:
            return jsonify({
                "success": False,
                "message": "File path not found"
            }), 404

        if storage_enabled() and statement.file_path.startswith("cases/"):
            signed_url = create_signed_file_url(statement.file_path)

            if not signed_url:
                return jsonify({
                    "success": False,
                    "message": "Could not generate signed file URL"
                }), 500

            return redirect(signed_url)

        if not os.path.exists(statement.file_path):
            return jsonify({
                "success": False,
                "message": "File not found on server"
            }), 404

        return send_file(
            statement.file_path,
            as_attachment=False
        )
    
    @app.route("/search-cases/<int:officer_id>", methods=["GET"])
    def search_cases(officer_id):

        query = request.args.get("q", "").strip()

        if not query:
            return jsonify({
                "success": False,
                "message": "Search query is required"
            }), 400

        officer = Officer.query.get(officer_id)

        if not officer:
            return jsonify({
                "success": False,
                "message": "Officer not found"
            }), 404

        search_pattern = f"%{query}%"

        matched_case_ids = set()

        # Search case names/status
        case_matches = Case.query.filter(
            or_(
                Case.case_name.ilike(search_pattern),
                Case.status.ilike(search_pattern),
                Case.access_type.ilike(search_pattern)
            )
        ).all()

        for case in case_matches:
            matched_case_ids.add(case.case_id)

        # Search people
        people_matches = Person.query.filter(
            or_(
                Person.name.ilike(search_pattern),
                Person.role.ilike(search_pattern)
            )
        ).all()

        for person in people_matches:
            matched_case_ids.add(person.case_id)

        # Search statements
        statement_matches = Statement.query.filter(
            or_(
                Statement.content.ilike(search_pattern),
                Statement.description.ilike(search_pattern),
                Statement.source.ilike(search_pattern)
            )
        ).all()

        for statement in statement_matches:
            person = Person.query.get(statement.person_id)

            if person:
                matched_case_ids.add(person.case_id)

        # Search evidence
        evidence_matches = Evidence.query.filter(
            or_(
                Evidence.source.ilike(search_pattern),
                Evidence.evidence_type.ilike(search_pattern),
                Evidence.description.ilike(search_pattern),
                Evidence.file_path.ilike(search_pattern)
            )
        ).all()

        for evidence in evidence_matches:
            matched_case_ids.add(evidence.case_id)

        # Search generated documents
        document_matches = Document.query.filter(
            or_(
                Document.document_type.ilike(search_pattern),
                Document.file_path.ilike(search_pattern)
            )
        ).all()

        for document in document_matches:
            matched_case_ids.add(document.case_id)

        results = []

        for case_id in matched_case_ids:

            if not officer_has_case_access(officer_id, case_id):
                continue

            case = Case.query.get(case_id)

            if case:
                results.append({
                    "case_id": case.case_id,
                    "case_name": case.case_name,
                    "created_by": case.created_by,
                    "status": case.status,
                    "access_type": case.access_type,
                    "created_at": str(case.created_at)
                })

        return jsonify({
            "success": True,
            "officer_id": officer_id,
            "query": query,
            "total_results": len(results),
            "results": results
        })
    
    @app.route("/edit-document/<int:document_id>", methods=["POST"])
    def edit_document(document_id):

        data = request.get_json()

        edited_by = data.get("edited_by")
        new_content = data.get("new_content")

        if not edited_by or not new_content:
            return jsonify({
                "success": False,
                "message": "edited_by and new_content are required"
            }), 400

        document = Document.query.get(document_id)

        if not document:
            return jsonify({
                "success": False,
                "message": "Document not found"
            }), 404

        officer = Officer.query.get(edited_by)

        if not officer:
            return jsonify({
                "success": False,
                "message": "Officer not found"
            }), 404

        if not officer_has_case_access(edited_by, document.case_id):
            return jsonify({
                "success": False,
                "message": "Access denied"
            }), 403

        if not document.file_path:
            return jsonify({
                "success": False,
                "message": "Document file path not found"
            }), 404

        if storage_enabled() and document.file_path.startswith("cases/"):
            old_content_bytes = download_from_storage(document.file_path)

            old_content = old_content_bytes.decode(
                "utf-8",
                errors="replace"
            )

            version = DocumentVersion(
                document_id=document_id,
                edited_by=edited_by,
                old_content=old_content
            )

            db.session.add(version)

            update_bytes_in_storage(
                new_content.encode("utf-8"),
                document.file_path,
                "text/plain; charset=utf-8"
            )

        else:
            if not os.path.exists(document.file_path):
                return jsonify({
                    "success": False,
                    "message": "Document file not found"
                }), 404

            with open(document.file_path, "r", encoding="utf-8") as file:
                old_content = file.read()

            version = DocumentVersion(
                document_id=document_id,
                edited_by=edited_by,
                old_content=old_content
            )

        db.session.add(version)

        with open(document.file_path, "w", encoding="utf-8") as file:
            file.write(new_content)

        db.session.commit()

        add_diary_event(
            document.case_id,
            f"Document edited: {document.document_type} by Officer ID {edited_by}"
        )

        return jsonify({
            "success": True,
            "message": "Document updated and previous version saved",
            "document_id": document_id,
            "version_id": version.version_id
        })
    
    @app.route("/document-versions/<int:document_id>", methods=["GET"])
    def get_document_versions(document_id):

        document = Document.query.get(document_id)

        if not document:
            return jsonify({
                "success": False,
                "message": "Document not found"
            }), 404

        versions = DocumentVersion.query.filter_by(
            document_id=document_id
        ).order_by(
            DocumentVersion.edited_at.desc()
        ).all()

        version_list = []

        for version in versions:
            version_list.append({
                "version_id": version.version_id,
                "document_id": version.document_id,
                "edited_by": version.edited_by,
                "old_content": version.old_content,
                "edited_at": str(version.edited_at)
            })

        return jsonify({
            "success": True,
            "document_id": document_id,
            "total_versions": len(version_list),
            "versions": version_list
        })
    
    @app.route("/seed-demo-data", methods=["POST"])
    def seed_demo_data():

        data = request.get_json(silent=True) or {}

        seed_key = data.get("seed_key")

        if seed_key != os.getenv("SEED_SECRET", "crimegpt-demo-seed"):
            return jsonify({
                "success": False,
                "message": "Invalid seed key"
            }), 403

        posts = [
            Post(post_id=1, post_name="Constable"),
            Post(post_id=2, post_name="Head Constable"),
            Post(post_id=3, post_name="Sub Inspector"),
            Post(post_id=4, post_name="Inspector"),
            Post(post_id=5, post_name="ACP")
        ]

        for post in posts:
            db.session.merge(post)

        officers = [
            Officer(
                officer_id=101,
                name="Rahul Patel",
                password="test123",
                post_id=1
            ),
            Officer(
                officer_id=102,
                name="Amit Shah",
                password="test123",
                post_id=3
            ),
            Officer(
                officer_id=103,
                name="Meera Singh",
                password="test123",
                post_id=4
            )
        ]

        for officer in officers:
            db.session.merge(officer)

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Demo posts and officers seeded successfully"
        })
    
    @app.route("/document-file/<int:document_id>", methods=["GET"])
    def get_document_file(document_id):

        officer_id = request.args.get("officer_id")

        if not officer_id:
            return jsonify({
                "success": False,
                "message": "officer_id is required"
            }), 400

        officer_id = int(officer_id)

        document = Document.query.get(document_id)

        if not document:
            return jsonify({
                "success": False,
                "message": "Document not found"
            }), 404

        if not officer_has_case_access(officer_id, document.case_id):
            return jsonify({
                "success": False,
                "message": "Access denied"
            }), 403

        if not document.file_path:
            return jsonify({
                "success": False,
                "message": "File path not found"
            }), 404

        if storage_enabled() and document.file_path.startswith("cases/"):
            signed_url = create_signed_file_url(document.file_path)

            if not signed_url:
                return jsonify({
                    "success": False,
                    "message": "Could not generate signed file URL"
                }), 500

            return redirect(signed_url)

        if not os.path.exists(document.file_path):
            return jsonify({
                "success": False,
                "message": "File not found on server"
            }), 404

        return send_file(
            document.file_path,
            as_attachment=False
        )