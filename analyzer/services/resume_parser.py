import os
import pymupdf as fitz
import docx
from django.conf import settings
from .text_cleaner import clean_text

class ResumeParsingError(Exception):
    pass

def extract_resume_text(file_path: str) -> str:
    """Extract raw text from a PDF or DOCX file, clean it, and return."""
    if not os.path.exists(file_path):
        raise ResumeParsingError("The resume file does not exist on disk.")

    # Basic path traversal protection: reject paths that resolve to locations outside the project tree
    # We consider any path containing '..' after normalization unsafe.
    normalized_path = os.path.normpath(file_path)
    if '..' in normalized_path.split(os.sep):
        raise ResumeParsingError("Resume file path contains illegal traversal components.")

    ext = os.path.splitext(file_path)[1].lower()
    
    if ext == '.pdf':
        return _extract_pdf_text(file_path)
    elif ext == '.docx':
        return _extract_docx_text(file_path)
    else:
        raise ResumeParsingError(f"Unsupported file format: {ext}")

def _extract_pdf_text(file_path: str) -> str:
    try:
        doc = fitz.open(file_path)
    except Exception:
        raise ResumeParsingError("We couldn't open this PDF file. It might be corrupted or invalid.")
        
    if doc.is_encrypted:
        doc.close()
        raise ResumeParsingError("The PDF file is password-protected. Please upload an unprotected file.")

    text_parts = []
    for page_num in range(len(doc)):
        try:
            page = doc.load_page(page_num)
            text_parts.append(page.get_text())
        except Exception:
            continue
            
    doc.close()
    
    raw_text = "\n".join(text_parts)
    cleaned = clean_text(raw_text)
    
    if not cleaned:
        raise ResumeParsingError(
            "We couldn't extract readable text from this resume. Please upload a text-based PDF or add your information manually."
        )
        
    return cleaned

def _extract_docx_text(file_path: str) -> str:
    try:
        doc = docx.Document(file_path)
    except Exception:
        raise ResumeParsingError("We couldn't open this DOCX file. It might be corrupted or invalid.")

    text_parts = []
    
    # Extract from paragraphs
    for p in doc.paragraphs:
        if p.text:
            text_parts.append(p.text)
            
    # Extract from tables
    for table in doc.tables:
        for row in table.rows:
            row_text = []
            for cell in row.cells:
                if cell.text:
                    row_text.append(cell.text.strip())
            if row_text:
                text_parts.append(" | ".join(row_text))

    raw_text = "\n".join(text_parts)
    cleaned = clean_text(raw_text)
    
    if not cleaned:
        raise ResumeParsingError(
            "We couldn't extract readable text from this resume. Please upload a text-based DOCX file or add your information manually."
        )
        
    return cleaned
