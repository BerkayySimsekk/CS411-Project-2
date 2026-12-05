"""Read applicant CV bytes into plain text for the keyword match."""

from __future__ import annotations

import io
import re
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

BACKEND_DIR = Path(__file__).resolve().parents[3]
UPLOADS_ROOT = BACKEND_DIR / "uploads" / "talent"
MAX_CV_BYTES = 5 * 1024 * 1024
MIN_READABLE_CHARS = 40
ALLOWED_CV_EXTENSIONS = {".pdf", ".docx", ".txt"}
_MIME = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
}


def sanitize_filename(filename: str) -> str:
    base = Path(filename).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned or "cv.txt"


def read_cv_upload(upload: UploadFile) -> tuple[str, bytes, str]:
    raw_name = upload.filename or "cv.txt"
    ext = Path(raw_name).suffix.lower()
    if ext not in ALLOWED_CV_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CV must be a .pdf, .docx, or .txt file.",
        )
    data = upload.file.read(MAX_CV_BYTES + 1)
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The CV file is empty.")
    if len(data) > MAX_CV_BYTES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="CV must be 5 MB or smaller.")
    filename = sanitize_filename(raw_name)
    if Path(filename).suffix.lower() != ext:
        filename = f"{filename}{ext}"
    return filename, data, _MIME[ext]


def extract_cv_text(filename: str, data: bytes, *, max_pdf_pages: int | None = None) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".txt":
        return data.decode("utf-8", errors="replace")
    if ext == ".docx":
        from docx import Document

        document = Document(io.BytesIO(data))
        return "\n".join(paragraph.text for paragraph in document.paragraphs)
    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        pages = reader.pages if max_pdf_pages is None else reader.pages[:max_pdf_pages]
        return "\n".join((page.extract_text() or "") for page in pages)
    return ""


def is_readable_cv(text: str) -> bool:
    return len(" ".join(text.split())) >= MIN_READABLE_CHARS


def store_cv_bytes(candidate_id: int, filename: str, data: bytes) -> str:
    folder = UPLOADS_ROOT / str(candidate_id)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / filename
    target.write_bytes(data)
    return f"{candidate_id}/{filename}"


def resolve_stored_cv(relative_path: str) -> Path:
    root = UPLOADS_ROOT.resolve()
    path = (UPLOADS_ROOT / relative_path).resolve()
    if root != path and root not in path.parents:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CV file not found.")
    if not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CV file not found.")
    return path
