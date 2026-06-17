from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()


# --------------------------
# POSTS TABLE
# --------------------------

class Post(db.Model):
    __tablename__ = "posts"

    post_id = db.Column(db.Integer, primary_key=True)
    post_name = db.Column(db.String(100), nullable=False)


# --------------------------
# OFFICERS TABLE
# --------------------------

class Officer(db.Model):
    __tablename__ = "officers"

    officer_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    password = db.Column(db.String(255), nullable=False)

    post_id = db.Column(
        db.Integer,
        db.ForeignKey('posts.post_id'),
        nullable=False
    )


# --------------------------
# CASES TABLE
# --------------------------

class Case(db.Model):
    __tablename__ = "cases"

    case_id = db.Column(db.Integer, primary_key=True)

    case_name = db.Column(db.String(200), nullable=False)

    created_by = db.Column(
        db.Integer,
        db.ForeignKey('officers.officer_id')
    )

    status = db.Column(
        db.String(50),
        default="Ongoing"
    )

    access_type = db.Column(
        db.String(50),
        default="All Officers"
    )

    minimum_post_id = db.Column(
        db.Integer,
        db.ForeignKey("posts.post_id")
    )

    created_at = db.Column(
        db.DateTime,
        default=db.func.now()
    )


# --------------------------
# CASE ACCESS TABLE
# --------------------------

class CaseAccess(db.Model):
    __tablename__ = "case_access"

    access_id = db.Column(db.Integer, primary_key=True)

    case_id = db.Column(
        db.Integer,
        db.ForeignKey('cases.case_id'),
        nullable=False
    )

    officer_id = db.Column(
        db.Integer,
        db.ForeignKey('officers.officer_id'),
        nullable=False
    )

    minimum_post_id = db.Column(
        db.Integer,
        db.ForeignKey('posts.post_id'),
        nullable=True
    )


# --------------------------
# PEOPLE TABLE
# --------------------------

class Person(db.Model):
    __tablename__ = "people"

    person_id = db.Column(db.Integer, primary_key=True)

    case_id = db.Column(
        db.Integer,
        db.ForeignKey('cases.case_id')
    )

    name = db.Column(db.String(150), nullable=False)

    role = db.Column(
        db.String(100),
        nullable=False
    )


# --------------------------
# STATEMENTS TABLE
# --------------------------

class Statement(db.Model):
    __tablename__ = "statements"

    statement_id = db.Column(
        db.Integer,
        primary_key=True
    )

    person_id = db.Column(
        db.Integer,
        db.ForeignKey('people.person_id')
    )

    recorded_by = db.Column(
        db.Integer,
        db.ForeignKey('officers.officer_id')
    )

    source = db.Column(
        db.String(50)
    )
    # voice / image / file / text

    content = db.Column(
        db.Text,
        nullable=False
    )

    file_path = db.Column(
        db.String(500)
    )

    description = db.Column(
        db.Text
    )

    created_at = db.Column(
        db.DateTime,
        default=db.func.now()
    )


# --------------------------
# EVIDENCE TABLE
# --------------------------

class Evidence(db.Model):
    __tablename__ = "evidence"

    evidence_id = db.Column(
        db.Integer,
        primary_key=True
    )

    case_id = db.Column(
        db.Integer,
        db.ForeignKey('cases.case_id')
    )

    uploaded_by = db.Column(
        db.Integer,
        db.ForeignKey('officers.officer_id')
    )

    source = db.Column(
        db.String(100)
    )

    evidence_type = db.Column(
        db.String(100)
    )

    description = db.Column(
        db.Text
    )

    file_path = db.Column(
        db.String(500)
    )

    uploaded_at = db.Column(
        db.DateTime,
        default=db.func.now()
    )


# --------------------------
# CASE DIARY TABLE
# --------------------------

class CaseDiary(db.Model):
    __tablename__ = "case_diary"

    diary_id = db.Column(
        db.Integer,
        primary_key=True
    )

    case_id = db.Column(
        db.Integer,
        db.ForeignKey('cases.case_id')
    )

    event = db.Column(
        db.Text,
        nullable=False
    )

    timestamp = db.Column(
        db.DateTime,
        default=db.func.now()
    )


# --------------------------
# AI SUMMARY TABLE
# --------------------------

class AISummary(db.Model):
    __tablename__ = "ai_summary"

    summary_id = db.Column(
        db.Integer,
        primary_key=True
    )

    case_id = db.Column(
        db.Integer,
        db.ForeignKey('cases.case_id')
    )

    summary_text = db.Column(
        db.Text
    )

    legal_sections = db.Column(
        db.Text
    )

    generated_at = db.Column(
        db.DateTime,
        default=db.func.now()
    )


# --------------------------
# CONSISTENCY REPORT TABLE
# --------------------------

class ConsistencyReport(db.Model):
    __tablename__ = "consistency_reports"

    report_id = db.Column(
        db.Integer,
        primary_key=True
    )

    case_id = db.Column(
        db.Integer,
        db.ForeignKey('cases.case_id')
    )

    matches = db.Column(
        db.Text
    )

    contradictions = db.Column(
        db.Text
    )

    generated_at = db.Column(
        db.DateTime,
        default=db.func.now()
    )


# --------------------------
# DOCUMENTS TABLE
# --------------------------

class Document(db.Model):
    __tablename__ = "documents"

    document_id = db.Column(
        db.Integer,
        primary_key=True
    )

    case_id = db.Column(
        db.Integer,
        db.ForeignKey('cases.case_id')
    )

    generated_by = db.Column(
        db.Integer,
        db.ForeignKey('officers.officer_id')
    )

    document_type = db.Column(
        db.String(100)
    )

    file_path = db.Column(
        db.String(500)
    )

    generated_at = db.Column(
        db.DateTime,
        default=db.func.now()
    )

class DocumentVersion(db.Model):
    __tablename__ = "document_versions"

    version_id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey("documents.document_id"))
    edited_by = db.Column(db.Integer, db.ForeignKey("officers.officer_id"))
    old_content = db.Column(db.Text)
    edited_at = db.Column(db.DateTime, default=db.func.now())