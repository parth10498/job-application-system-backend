import os
import shutil
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session
from app.db import get_db
from app.config import settings
from app.models.models import CV, User
from app.schemas.schemas import CVResponse, CVUpdateParsed, ParsedCVData
from app.services.security import get_current_user
from app.services.cv_parser import extract_text_from_file, parse_cv_content
from app.services.embeddings import get_embedding

router = APIRouter(prefix="/cv", tags=["CV / Resume"])

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

@router.post("/upload", response_model=CVResponse)
async def upload_cv(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file extension {ext}. Allowed: PDF, DOCX, TXT"
        )

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    file_path = os.path.join(settings.UPLOAD_DIR, f"user_{current_user.id}_{file.filename}")

    # Read and validate size
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File size exceeds 10MB limit.")

    with open(file_path, "wb") as f:
        f.write(content)

    try:
        raw_text = extract_text_from_file(file_path)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to extract text from CV: {str(e)}")

    if not raw_text.strip():
        raise HTTPException(status_code=400, detail="Uploaded CV contains no extractable text.")

    # Parse with LLM or heuristic
    parsed_json, embedding = parse_cv_content(raw_text)

    # Upsert or insert CV
    cv_obj = db.query(CV).filter(CV.user_id == current_user.id).order_by(CV.created_at.desc()).first()
    if not cv_obj:
        cv_obj = CV(
            user_id=current_user.id,
            file_path=file_path,
            raw_text=raw_text,
            parsed_json=parsed_json.model_dump(),
            embedding=embedding
        )
        db.add(cv_obj)
    else:
        cv_obj.file_path = file_path
        cv_obj.raw_text = raw_text
        cv_obj.parsed_json = parsed_json.model_dump()
        cv_obj.embedding = embedding

    db.commit()
    db.refresh(cv_obj)

    return CVResponse(
        id=cv_obj.id,
        user_id=cv_obj.user_id,
        file_path=cv_obj.file_path,
        parsed_json=parsed_json,
        created_at=cv_obj.created_at
    )

@router.get("", response_model=CVResponse)
def get_cv(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cv_obj = db.query(CV).filter(CV.user_id == current_user.id).order_by(CV.created_at.desc()).first()
    if not cv_obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No CV found.")
    
    return CVResponse(
        id=cv_obj.id,
        user_id=cv_obj.user_id,
        file_path=cv_obj.file_path,
        parsed_json=ParsedCVData.model_validate(cv_obj.parsed_json),
        created_at=cv_obj.created_at
    )

@router.put("/parsed", response_model=CVResponse)
def update_parsed_cv(
    update_in: CVUpdateParsed,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    cv_obj = db.query(CV).filter(CV.user_id == current_user.id).order_by(CV.created_at.desc()).first()
    if not cv_obj:
        raise HTTPException(status_code=404, detail="No CV found to update.")

    cv_obj.parsed_json = update_in.parsed_json.model_dump()

    # Re-compute embedding based on updated skills and roles
    emb_content = f"{update_in.parsed_json.summary}\nRoles: {', '.join(update_in.parsed_json.titles)}\nSkills: {', '.join(update_in.parsed_json.skills)}"
    cv_obj.embedding = get_embedding(emb_content)

    db.commit()
    db.refresh(cv_obj)

    return CVResponse(
        id=cv_obj.id,
        user_id=cv_obj.user_id,
        file_path=cv_obj.file_path,
        parsed_json=update_in.parsed_json,
        created_at=cv_obj.created_at
    )
