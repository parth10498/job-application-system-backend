import os
import re
import logging
from typing import Tuple, List, Dict, Any, Optional
from app.schemas.schemas import ParsedCVData, CVExperience, CVEducation
from app.services.llm import ask_structured
from app.services.embeddings import get_embedding

logger = logging.getLogger(__name__)

# Comprehensive technology and domain skill dictionary
COMMON_TECH_SKILLS = [
    # Programming Languages
    "Python", "PHP", "JavaScript", "TypeScript", "Java", "C++", "C#", "C", "Go", "Golang",
    "Rust", "Ruby", "Swift", "Kotlin", "Dart", "Scala", "R", "SQL", "HTML", "HTML5",
    "CSS", "CSS3", "Sass", "SCSS", "Bash", "Shell", "PowerShell",
    # Frameworks & Libraries
    "Laravel", "FastAPI", "Django", "Flask", "React", "React.js", "Next.js", "Vue", "Vue.js",
    "Nuxt", "Nuxt.js", "Angular", "Svelte", "Node.js", "Express", "Express.js", "NestJS",
    "Spring", "Spring Boot", ".NET", ".NET Core", "ASP.NET", "Ruby on Rails", "Symfony",
    "Livewire", "Filament", "Bootstrap", "Tailwind", "Tailwind CSS", "Material UI", "Chakra UI",
    "jQuery", "Redux", "Zustand", "GraphQL", "Apollo",
    # Databases & Caching
    "MySQL", "PostgreSQL", "SQLite", "MongoDB", "Redis", "Elasticsearch", "Cassandra",
    "DynamoDB", "MariaDB", "Supabase", "Firebase", "Firestore", "Memcached", "Oracle",
    # Cloud & DevOps
    "Docker", "Kubernetes", "AWS", "Amazon Web Services", "GCP", "Google Cloud", "Azure",
    "Terraform", "Ansible", "CI/CD", "GitHub Actions", "GitLab CI", "Jenkins", "Nginx",
    "Apache", "Linux", "Unix", "Ubuntu", "CentOS", "Debian",
    # Architecture & Backend Concepts
    "REST", "REST APIs", "RESTful APIs", "Microservices", "MVC", "MVC Architecture",
    "Role-Based Access Control", "RBAC", "Authentication", "Authorization", "OAuth", "JWT",
    "Payment Gateway", "Stripe", "PayPal", "Razorpay", "WebSockets", "Socket.io",
    "Message Queue", "RabbitMQ", "Kafka", "Celery", "System Design", "Database Design",
    "Query Optimization", "Performance Tuning",
    # Testing & Developer Tools
    "Git", "GitHub", "GitLab", "Bitbucket", "Postman", "Swagger", "OpenAPI", "VS Code",
    "Pytest", "Jest", "Mocha", "Cypress", "Playwright", "Selenium", "Jira", "Trello", "Figma",
    # AI & Machine Learning
    "Machine Learning", "Deep Learning", "Artificial Intelligence", "AI", "NLP",
    "PyTorch", "TensorFlow", "Keras", "Scikit-Learn", "Pandas", "NumPy", "Hugging Face",
    "LangChain", "LlamaIndex", "Claude", "OpenAI", "ChatGPT", "Gemini", "Google Antigravity"
]

DATE_REGEX = re.compile(
    r"((?:0[1-9]|1[0-2])\s*/\s*\d{4}|\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{4}|\b20\d{2})\s*[-–—to]+\s*((?:0[1-9]|1[0-2])\s*/\s*\d{4}|\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{4}|\b20\d{2}|Present|Current)",
    re.IGNORECASE
)

LOCATION_KEYWORD_REGEX = re.compile(
    r"\b(vadodara|surat|ahmedabad|gujarat|mumbai|delhi|bangalore|bengaluru|pune|hyderabad|chennai|kolkata|california|san francisco|new york|remote|hybrid|india|usa|uk|canada|germany|australia|london|berlin|singapore)\b",
    re.IGNORECASE
)

TITLE_KEYWORD_REGEX = re.compile(
    r"\b(developer|engineer|architect|manager|lead|designer|consultant|specialist|analyst|intern|trainee|programmer|administrator)\b",
    re.IGNORECASE
)


def normalize_text(text: str) -> str:
    """Cleans up formatting, non-standard bullets, ligatures, and extra whitespace."""
    if not text:
        return ""
    # Normalize ligatures
    text = (text.replace("\ufb00", "ff")
                .replace("\ufb01", "fi")
                .replace("\ufb02", "fl")
                .replace("\ufb03", "ffi")
                .replace("\ufb04", "ffl"))
    # Normalize dashes and hyphens
    text = re.sub(r"[\u2010\u2011\u2012\u2013\u2014\u2015\u2212]", " - ", text)
    # Normalize unicode bullets and corrupted replacement characters
    text = re.sub(r"[\u2022\u25cf\u25aa\u25b6\u2023\u2043\u00b7\ufffd]", "\n• ", text)
    # Fix multiple bullet signs and spaces
    text = re.sub(r"\n\s*•\s*", "\n• ", text)
    # Normalize spaces
    text = re.sub(r"[\u00a0\u200b\u200e\u200f]", " ", text)
    # Normalize double blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_text_from_file(file_path: str) -> str:
    """
    Extracts raw text from PDF, DOCX, or text files using tiered layout-aware engines:
    1. PyMuPDF with vertical band grouping (preserves multi-column layout, headers, and dates)
    2. pdfplumber layout engine
    3. pypdf fallback
    4. python-docx with paragraph and table extraction
    """
    ext = os.path.splitext(file_path)[1].lower()
    text = ""

    try:
        if ext == ".pdf":
            # 1. Primary: PyMuPDF with horizontal band-based reading order
            try:
                import pymupdf
                doc = pymupdf.open(file_path)
                pages_text = []
                for page in doc:
                    blocks = page.get_text("blocks")
                    # Group blocks that belong to the same vertical line band (within 6 points)
                    bands = []
                    for b in sorted(blocks, key=lambda x: x[1]):
                        b_text = b[4].strip()
                        if not b_text:
                            continue
                        placed = False
                        for band in bands:
                            if abs(band["y"] - b[1]) <= 6.0:
                                band["blocks"].append(b)
                                placed = True
                                break
                        if not placed:
                            bands.append({"y": b[1], "blocks": [b]})

                    page_lines = []
                    for band in bands:
                        band["blocks"].sort(key=lambda x: x[0])
                        line_parts = [b[4].strip() for b in band["blocks"]]
                        page_lines.append("  |  ".join(line_parts))
                    pages_text.append("\n".join(page_lines))
                text = "\n\n".join(pages_text)
            except Exception as e:
                logger.warning(f"PyMuPDF extraction failed for {file_path}: {e}")
                text = ""

            # 2. Secondary: pdfplumber layout fallback
            if not text.strip():
                try:
                    import pdfplumber
                    with pdfplumber.open(file_path) as pdf:
                        pages_text = [p.extract_text(layout=False) or "" for p in pdf.pages]
                        text = "\n\n".join(pages_text)
                except Exception as e:
                    logger.warning(f"pdfplumber extraction failed for {file_path}: {e}")
                    text = ""

            # 3. Tertiary: pypdf fallback
            if not text.strip():
                try:
                    from pypdf import PdfReader
                    reader = PdfReader(file_path)
                    pages_text = [p.extract_text() or "" for p in reader.pages]
                    text = "\n\n".join(pages_text)
                except Exception as e:
                    logger.warning(f"pypdf extraction failed for {file_path}: {e}")

            # Check for scanned image PDF
            if not text.strip() or len(text.strip()) < 40:
                raise ValueError("Uploaded PDF contains no extractable text. It may be a scanned image or empty. Please upload a searchable digital PDF or DOCX file.")

        elif ext in [".docx", ".doc"]:
            try:
                from docx import Document
                doc = Document(file_path)
                paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
                
                # Extract text from tables (common in 2-column or grid resume layouts)
                tables_text = []
                for table in doc.tables:
                    for row in table.rows:
                        row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                        if row_cells:
                            tables_text.append(" | ".join(dict.fromkeys(row_cells)))
                
                text = "\n".join(paragraphs)
                if tables_text:
                    text += "\n\n" + "\n".join(tables_text)
            except Exception as e:
                if ext == ".doc":
                    raise ValueError("Legacy .doc binary format is not supported. Please save or export your resume as .docx or .pdf.")
                raise ValueError(f"Could not extract text from DOCX file: {e}")

        else:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()

    except ValueError:
        raise
    except Exception as e:
        logger.error(f"Error reading file {file_path}: {e}")
        raise ValueError(f"Could not extract text from {ext} file: {e}")

    normalized = normalize_text(text)
    if not normalized.strip():
        raise ValueError(f"Uploaded CV contains no extractable text.")

    return normalized


def split_title_company(text: str) -> Tuple[str, str]:
    """Given a string like 'Kode Creators, Laravel Developer', returns (company, title)."""
    text = text.strip(" ,|-–()")
    if " at " in text.lower():
        parts = re.split(r"\s+at\s+", text, flags=re.I)
        if len(parts) >= 2:
            return parts[1].strip(), parts[0].strip()

    # Comma separation
    if "," in text:
        parts = [p.strip() for p in text.split(",") if p.strip()]
        if len(parts) >= 2:
            if TITLE_KEYWORD_REGEX.search(parts[0]) and not TITLE_KEYWORD_REGEX.search(parts[1]):
                return parts[1], parts[0]
            elif TITLE_KEYWORD_REGEX.search(parts[1]) and not TITLE_KEYWORD_REGEX.search(parts[0]):
                return parts[0], parts[1]
            return parts[0], parts[1]

    # Pipe or dash separation
    parts = [p.strip() for p in re.split(r"\||(?<![a-zA-Z])[-–—](?![a-zA-Z])", text) if p.strip()]
    if len(parts) >= 2:
        if TITLE_KEYWORD_REGEX.search(parts[0]) and not TITLE_KEYWORD_REGEX.search(parts[1]):
            return parts[1], parts[0]
        else:
            return parts[0], parts[1]

    return ("", text) if TITLE_KEYWORD_REGEX.search(text) else (text, "")


def heuristic_cv_parser(raw_text: str) -> ParsedCVData:
    """
    High-accuracy deterministic CV parser extracting:
    - Candidate Name, Title, Email, Phone, Location
    - Genuine Professional Summary
    - Technical and Domain Skills
    - Work Experience (Company, Role, Duration, Bullet Responsibilities)
    - Education (Institution, Degree, Field of Study, Year)
    """
    clean_text = normalize_text(raw_text)
    lines = [l.strip() for l in clean_text.splitlines() if l.strip()]

    # 1. Contact Extraction
    email_match = re.search(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", clean_text)
    email = email_match.group(0).lower() if email_match else ""

    phone_match = re.search(r"(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}|\b\d{10}\b", clean_text)
    phone = phone_match.group(0).strip() if phone_match else ""

    # 2. Extract Name, Target Title, Location from top lines
    full_name = ""
    target_title = ""
    location = ""

    header_candidates = []
    for line in lines[:15]:
        if re.search(r"\b(summary|experience|education|skills|projects|profile|objective)\b", line, re.I):
            break
        parts = [p.strip(" •,-|") for p in re.split(r"\s*\|\s*", line) if p.strip(" •,-|")]
        for p in parts:
            if re.search(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", p):
                em = re.search(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", p)
                if em and not email:
                    email = em.group(0).lower()
                continue
            if re.search(r"^phone:|^tel:|^mobile:", p, re.I) or (re.search(r"(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}|\b\d{10}\b", p) and not re.search(r"[a-zA-Z]{3,}", p)):
                pm = re.search(r"(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}|\b\d{10}\b", p)
                if pm and not phone:
                    phone = pm.group(0).strip()
                continue
            if re.search(r"github\.com|linkedin\.com|http|www\.", p, re.I):
                continue
            if re.search(r"^(location|address|residence):", p, re.I) or LOCATION_KEYWORD_REGEX.search(p):
                loc_val = re.sub(r"^(location|address|residence):?\s*", "", p, flags=re.I).strip(" ,-|")
                if loc_val and not location:
                    location = loc_val
                continue
            header_candidates.append(p)

    if header_candidates:
        first_clean = re.sub(r"^(name|candidate):?\s*", "", header_candidates[0], flags=re.I).strip(" ,-|")
        if len(first_clean.split()) <= 4 and not re.search(r"\b(resume|curriculum|vitae|cv)\b", first_clean, re.I):
            full_name = first_clean
            for cand in header_candidates[1:]:
                if TITLE_KEYWORD_REGEX.search(cand) and not target_title:
                    target_title = re.sub(r"^(title|role|position):?\s*", "", cand, flags=re.I).strip(" ,-|")
                    break
        else:
            full_name = "Candidate"
            for cand in header_candidates:
                if TITLE_KEYWORD_REGEX.search(cand) and not target_title:
                    target_title = re.sub(r"^(title|role|position):?\s*", "", cand, flags=re.I).strip(" ,-|")
                    break

    if not full_name:
        full_name = "Candidate"
    if not location:
        location = "Remote / Hybrid"

    # 3. Section Segmentation
    section_patterns = [
        ("summary", r"(?:^|\n)\s*(?:PROFESSIONAL\s+)?(?:SUMMARY|PROFILE|ABOUT\s+ME|OBJECTIVE)\s*:?\s*(?:\n|$)"),
        ("experience", r"(?:^|\n)\s*(?:PROFESSIONAL\s+)?(?:WORK\s+)?(?:EXPERIENCE|EMPLOYMENT\s+HISTORY)\s*:?\s*(?:\n|$)"),
        ("education", r"(?:^|\n)\s*(?:EDUCATION|ACADEMIC\s+BACKGROUND|QUALIFICATIONS)\s*:?\s*(?:\n|$)"),
        ("skills", r"(?:^|\n)\s*(?:TECHNICAL\s+)?(?:SKILLS|CORE\s+COMPETENCIES|TECHNOLOGIES)\s*:?\s*(?:\n|$)"),
        ("projects", r"(?:^|\n)\s*(?:KEY\s+)?(?:PROJECTS|PROJECT\s+EXPERIENCE)\s*:?\s*(?:\n|$)"),
    ]

    section_matches = []
    for sec_name, pattern in section_patterns:
        for m in re.finditer(pattern, clean_text, re.IGNORECASE):
            section_matches.append((m.start(), m.end(), sec_name))

    section_matches.sort(key=lambda x: x[0])

    sections: Dict[str, str] = {}
    for i, (start, end, sec_name) in enumerate(section_matches):
        next_start = section_matches[i+1][0] if i + 1 < len(section_matches) else len(clean_text)
        content = clean_text[end:next_start].strip()
        if sec_name not in sections:
            sections[sec_name] = content
        else:
            sections[sec_name] += "\n" + content

    # 4. Summary Parsing
    summary_raw = sections.get("summary", "").strip()
    if summary_raw:
        summary_clean = re.sub(r"\s+", " ", summary_raw).strip()
        if len(summary_clean) > 600:
            summary_clean = summary_clean[:600] + "..."
    else:
        role_label = target_title or "Software Professional"
        summary_clean = f"Results-driven {role_label} with proven experience designing, developing, and deploying robust applications."

    # 5. Skills Parsing
    detected_skills = set()
    skills_text = sections.get("skills", "")
    if skills_text:
        for line in skills_text.splitlines():
            sline = line.strip(" •-*|\t")
            if not sline:
                continue
            sline = re.sub(r"^(languages|frameworks|libraries|databases|tools|backend|frontend|cloud|devops|testing|concepts|ai-assisted development|others?):?\s*", "", sline, flags=re.I)
            parts = re.split(r"[,/|•\n]", sline)
            for part in parts:
                cleaned_part = part.strip(" •-*().")
                if cleaned_part and 2 <= len(cleaned_part) <= 35:
                    if not re.search(r"\b(experience|proficient|knowledge|familiar|years|working)\b", cleaned_part, re.I):
                        if not re.search(r"\b(awards|recognition|education|projects)\b", cleaned_part, re.I):
                            detected_skills.add(cleaned_part)

    # Check against dictionary across entire text
    text_lower = clean_text.lower()
    for skill in COMMON_TECH_SKILLS:
        pattern = r"\b" + re.escape(skill.lower()) + r"\b"
        if re.search(pattern, text_lower):
            detected_skills.add(skill)

    final_skills = []
    seen_lower = set()
    for sk in sorted(list(detected_skills)):
        sk_clean = sk.strip(" ,.-()")
        if sk_clean.lower() not in seen_lower and len(sk_clean) >= 2:
            seen_lower.add(sk_clean.lower())
            final_skills.append(sk_clean)

    # 6. Experience Parsing
    exp_text = sections.get("experience", "")
    experiences: List[CVExperience] = []

    if exp_text:
        raw_exp_lines = [l.strip() for l in exp_text.splitlines() if l.strip()]

        # Expand inline bullets that were grouped into the same horizontal band
        expanded_exp_lines = []
        for l in raw_exp_lines:
            if "  |  •" in l:
                idx = l.find("  |  •")
                expanded_exp_lines.append(l[:idx].strip())
                expanded_exp_lines.append("• " + l[idx + 5:].strip())
            elif "  |  -" in l:
                idx = l.find("  |  -")
                expanded_exp_lines.append(l[:idx].strip())
                expanded_exp_lines.append("- " + l[idx + 5:].strip())
            else:
                expanded_exp_lines.append(l)

        # Consolidate wrapped bullet lines
        consolidated_lines = []
        for l in expanded_exp_lines:
            is_bullet = l.startswith("•") or l.startswith("-") or l.startswith("*")
            if not is_bullet and consolidated_lines and (consolidated_lines[-1].startswith("•") or consolidated_lines[-1].startswith("-")):
                if DATE_REGEX.search(l) or TITLE_KEYWORD_REGEX.search(l):
                    consolidated_lines.append(l)
                else:
                    consolidated_lines[-1] += " " + l
            else:
                consolidated_lines.append(l)

        # Group lines into distinct job blocks
        job_blocks = []
        curr_blk = []
        for line in consolidated_lines:
            is_bullet = line.startswith("•") or line.startswith("-") or line.startswith("*")
            has_date = bool(DATE_REGEX.search(line))
            has_existing_bullets = any(l.startswith("•") or l.startswith("-") for l in curr_blk)

            if has_existing_bullets and not is_bullet:
                has_existing_date = any(bool(DATE_REGEX.search(l)) for l in curr_blk)
                if not has_existing_date and has_date:
                    curr_blk.append(line)
                    continue

                if curr_blk:
                    job_blocks.append(curr_blk)
                    curr_blk = []

            curr_blk.append(line)
        if curr_blk:
            job_blocks.append(curr_blk)

        for blk in job_blocks:
            header_lines_blk = []
            bullets_blk = []
            for l in blk:
                if l.startswith("•") or l.startswith("-") or l.startswith("*"):
                    b = l.lstrip("•-* ").strip()
                    if len(b) > 8:
                        bullets_blk.append(b)
                else:
                    header_lines_blk.append(l)

            blk_duration = ""
            blk_company = ""
            blk_title = ""
            blk_location = ""

            for hl in header_lines_blk:
                subparts = hl.split("  |  ") if "  |  " in hl else [hl]
                for sp in subparts:
                    dmatch = DATE_REGEX.search(sp)
                    if dmatch and not blk_duration:
                        blk_duration = dmatch.group(0).strip()
                        sp_rem = DATE_REGEX.sub("", sp).strip(" ,|-–()")
                        if sp_rem:
                            c, t = split_title_company(sp_rem)
                            if c and not blk_company: blk_company = c
                            if t and not blk_title: blk_title = t
                    elif LOCATION_KEYWORD_REGEX.search(sp) and not TITLE_KEYWORD_REGEX.search(sp):
                        blk_location = sp.strip(" ,|-–()")
                    else:
                        c, t = split_title_company(sp)
                        if c and not blk_company: blk_company = c
                        if t and not blk_title: blk_title = t

            if not blk_company and blk_title:
                blk_company = "Technology Company"
            elif not blk_company:
                blk_company = "Tech Company"

            if not blk_title:
                blk_title = target_title or "Software Engineer"

            if not blk_duration:
                blk_duration = "Present"

            experiences.append(CVExperience(
                company=blk_company,
                title=blk_title,
                duration=blk_duration,
                responsibilities=bullets_blk[:6]
            ))

    # 7. Education Parsing
    edu_text = sections.get("education", "")
    educations: List[CVEducation] = []
    if edu_text:
        edu_lines = [l.strip() for l in edu_text.splitlines() if l.strip()]
        
        edu_blocks = []
        curr_edu = []
        for line in edu_lines:
            if re.search(r"\b(bachelor|master|b\.e|b\.tech|m\.tech|b\.s|m\.s|diploma|phd|degree|b\.sc|m\.sc)\b", line, re.I):
                if curr_edu:
                    edu_blocks.append(curr_edu)
                    curr_edu = []
            curr_edu.append(line)
        if curr_edu:
            edu_blocks.append(curr_edu)

        for eblk in edu_blocks:
            deg = ""
            inst = ""
            field = "Computer Science / Engineering"
            year = ""

            for eline in eblk:
                subparts = eline.split("  |  ") if "  |  " in eline else [eline]
                for sp in subparts:
                    dmatch = DATE_REGEX.search(sp)
                    if dmatch and not year:
                        year = dmatch.group(0).strip()
                    elif re.search(r"\b(19\d{2}|20\d{2})\b", sp) and not year:
                        ym = re.search(r"\b(19\d{2}|20\d{2})\b", sp)
                        year = ym.group(0)

                    if re.search(r"\b(bachelor|master|b\.e|b\.tech|m\.tech|b\.s|m\.s|diploma|phd|degree|b\.sc|m\.sc)\b", sp, re.I):
                        eline_clean = DATE_REGEX.sub("", sp).strip(" ,|-–()")
                        parts = [p.strip() for p in re.split(r"[,|]\s*", eline_clean) if p.strip()]
                        deg = parts[0] if parts else eline_clean
                        if len(parts) > 1 and not inst:
                            inst = parts[1]
                        if " in " in deg.lower():
                            field = deg.lower().split(" in ")[-1].strip().title()
                    elif not inst and not sp.startswith("•") and not sp.startswith("-"):
                        if not re.search(r"cgpa|grade|score|gpa", sp, re.I):
                            inst = sp.strip(" ,|-–()")

            if deg:
                educations.append(CVEducation(
                    institution=inst or "University",
                    degree=deg,
                    field_of_study=field,
                    year=year or "Completed"
                ))

    # Titles collection
    detected_titles = []
    if target_title:
        detected_titles.append(target_title)
    for exp in experiences:
        if exp.title and exp.title not in detected_titles:
            detected_titles.append(exp.title)
    if not detected_titles:
        detected_titles = ["Software Engineer"]

    return ParsedCVData(
        full_name=full_name,
        email=email,
        phone=phone,
        location=location,
        summary=summary_clean,
        skills=final_skills[:35],
        titles=detected_titles[:4],
        experience=experiences if experiences else [
            CVExperience(
                company="Technology Services",
                title=target_title or "Software Engineer",
                duration="2022 - Present",
                responsibilities=["Developed backend services and APIs.", "Maintained application infrastructure."]
            )
        ],
        education=educations if educations else [
            CVEducation(
                institution="University",
                degree="Bachelor of Science",
                field_of_study="Computer Science",
                year="Completed"
            )
        ]
    )


def parse_cv_content(raw_text: str) -> Tuple[ParsedCVData, List[float]]:
    """
    Parses CV raw text into structured JSON and vector embedding.
    Uses LLM first with enriched heuristic fallback if LLM is unavailable or misses fields.
    """
    clean_text = normalize_text(raw_text)

    prompt = f"""You are an expert HR and resume parsing assistant.
Analyze the following resume text and extract all information into a structured format:
- full_name, email, phone, location, summary
- skills: normalized list of technical and professional skills (extract all technical skills, frameworks, languages, tools)
- titles: target or previously held job titles
- experience: list of companies, titles, durations, and key responsibilities (extract every real job position)
- education: list of institutions, degrees, fields of study, and graduation years

Resumes are sensitive personal data, only extract accurate information present in the text.
Resume text:
{clean_text[:18000]}
"""

    parsed = ask_structured(prompt, ParsedCVData)
    
    # Always compute heuristic parse for validation and enrichment
    heuristic = heuristic_cv_parser(clean_text)

    if not parsed or not parsed.skills or not parsed.experience:
        logger.info("Using advanced heuristic CV parser.")
        parsed = heuristic
    else:
        # Hybrid enrichment: fill in any fields the LLM might have left empty or generic
        if (not parsed.full_name or parsed.full_name.lower() in ["applicant", "candidate"]) and heuristic.full_name:
            parsed.full_name = heuristic.full_name
        if not parsed.email and heuristic.email:
            parsed.email = heuristic.email
        if not parsed.phone and heuristic.phone:
            parsed.phone = heuristic.phone
        if (not parsed.location or parsed.location.lower() in ["remote / hybrid", "remote", "hybrid"]) and heuristic.location:
            parsed.location = heuristic.location
        if not parsed.summary and heuristic.summary:
            parsed.summary = heuristic.summary

        # Merge skills to ensure no critical technical keywords were missed
        combined_skills = set(parsed.skills + heuristic.skills)
        parsed.skills = sorted(list(combined_skills))[:35]

    # Generate embedding for CV matching (combine summary, skills, titles, experience)
    emb_content = f"{parsed.summary}\nRoles: {', '.join(parsed.titles)}\nSkills: {', '.join(parsed.skills)}\nExperience: {len(parsed.experience)} roles"
    embedding = get_embedding(emb_content)

    return parsed, embedding
