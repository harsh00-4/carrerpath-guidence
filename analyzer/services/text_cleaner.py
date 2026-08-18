import re

def clean_text(text: str) -> str:
    if not text:
        return ""
    
    # Normalize line endings
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    # Strip control characters except newline and tab
    text = re.sub(r'[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f-\xff]', ' ', text)
    
    lines = text.splitlines()
    cleaned_lines = []
    for line in lines:
        # Collapse multiple spaces into one space
        line = re.sub(r'[ \t]+', ' ', line).strip()
        # Collapse repeated separators
        line = re.sub(r'[-_*=]{3,}', ' ', line).strip()
        # Clean any trailing spaces from separator replacement
        line = re.sub(r'[ \t]+', ' ', line).strip()
        cleaned_lines.append(line)
        
    cleaned_text = "\n".join(cleaned_lines)
    # Collapse multiple newlines into max 2
    cleaned_text = re.sub(r'\n{3,}', '\n\n', cleaned_text)
    return cleaned_text.strip()
