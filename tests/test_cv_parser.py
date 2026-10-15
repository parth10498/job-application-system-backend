import os
import pytest
from app.services.cv_parser import (
    extract_text_from_file,
    parse_cv_content,
    heuristic_cv_parser,
    normalize_text
)

def test_normalize_text():
    raw = "Senior\ufb01Developer\u2013Lead\n• Bullet 1\n\ufffd Bullet 2"
    cleaned = normalize_text(raw)
    assert "fi" in cleaned
    assert " - " in cleaned
    assert "Bullet 1" in cleaned
    assert "Bullet 2" in cleaned

def test_extract_and_parse_user5_txt():
    file_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "uploads", "user_5_resume.txt")
    if not os.path.exists(file_path):
        pytest.skip("user_5_resume.txt not present")

    text = extract_text_from_file(file_path)
    assert "Alex Developer" in text
    assert "alex.dev@example.com" in text

    parsed, emb = parse_cv_content(text)
    assert parsed.full_name == "Alex Developer"
    assert parsed.email == "alex.dev@example.com"
    assert "555" in parsed.phone
    assert "San Francisco" in parsed.location
    assert "Python" in parsed.skills
    assert "FastAPI" in parsed.skills
    assert len(parsed.experience) >= 2
    
    # Check that real companies are extracted instead of placeholders
    companies = [e.company for e in parsed.experience]
    assert any("Nexus Cloud" in c for c in companies)
    assert any("CodeCraft" in c for c in companies)

    # Check education
    assert len(parsed.education) >= 1
    assert any("California" in e.institution or "Berkeley" in e.degree for e in parsed.education)
    assert len(emb) == 384

def test_extract_and_parse_user7_pdf():
    pdf_name = "user_7_PARTH_CHAUDHARI_FlowCV_Resume_2026-10-06 (1).pdf"
    file_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "uploads", pdf_name)
    if not os.path.exists(file_path):
        pytest.skip("user_7 PDF not present")

    text = extract_text_from_file(file_path)
    assert len(text) > 500
    assert "PARTH CHAUDHARI" in text
    assert "chaudhariparth9@gmail.com" in text

    parsed, emb = parse_cv_content(text)
    assert "PARTH" in parsed.full_name.upper()
    assert parsed.email == "chaudhariparth9@gmail.com"
    assert "9712165616" in parsed.phone
    assert "Laravel Developer" in parsed.titles
    
    # Check skills
    skills_upper = [s.upper() for s in parsed.skills]
    assert "LARAVEL" in skills_upper
    assert "PHP" in skills_upper
    assert "MYSQL" in skills_upper

    # Check experience
    exp_companies = [e.company for e in parsed.experience]
    assert any("Kode Creators" in c for c in exp_companies)
    assert any("Netizens Technologies" in c for c in exp_companies)

    # Verify responsibilities are captured
    first_exp = next(e for e in parsed.experience if "Kode Creators" in e.company)
    assert len(first_exp.responsibilities) >= 2

    # Check education
    assert len(parsed.education) >= 1
    assert any("Computer" in (ed.degree + " " + ed.field_of_study) for ed in parsed.education)
    assert len(emb) == 384
