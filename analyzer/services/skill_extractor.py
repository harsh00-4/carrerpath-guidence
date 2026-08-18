import re
from jobs.models import Skill
from analyzer.models import ResumeSkillDetection

def is_boundary_safe(text: str, start: int, end: int, term: str) -> bool:
    # 1. Check preceding character
    if start > 0:
        prec = text[start - 1]
        if prec.isalnum() or prec in ('+', '#', '-'):
            return False
        if prec == '.' and not term.startswith('.'):
            return False
            
    # 2. Check following character
    if end < len(text):
        foll = text[end]
        if foll.isalnum() or foll in ('+', '#', '-'):
            return False
        if foll == '.':
            if end + 1 < len(text) and text[end + 1].isalnum():
                return False
                
    return True

def extract_skills_from_text(resume_instance, text: str):
    """Detect skills in the clean text using Skill model names and aliases, and save detections."""
    if not text:
        return
        
    # Clear previous detections first (reprocessing behavior)
    ResumeSkillDetection.objects.filter(resume=resume_instance).delete()
    
    # Load all skills
    skills = Skill.objects.all()
    
    for skill in skills:
        # Build set of matchable terms
        terms = [skill.name]
        if skill.aliases:
            for alias in skill.aliases.split(','):
                alias_clean = alias.strip()
                if alias_clean:
                    terms.append(alias_clean)
                    
        # Sort terms so that longer terms are matched first
        terms = sorted(list(set(terms)), key=len, reverse=True)
        
        matched = False
        evidence_sentence = ""
        confidence = "medium"
        
        for term in terms:
            escaped_term = re.escape(term)
            pattern = re.compile(escaped_term, re.IGNORECASE)
            
            # Find all potential matches
            for match in pattern.finditer(text):
                match_start = match.start()
                match_end = match.end()
                
                if is_boundary_safe(text, match_start, match_end, term):
                    matched = True
                    if term.lower() == skill.name.lower():
                        confidence = "high"
                    else:
                        confidence = "medium"
                        
                    # Extract sentence containing the match as evidence
                    start_idx = match_start
                    while start_idx > 0:
                        char = text[start_idx - 1]
                        if char in ('.', '\n', '!', '?'):
                            break
                        start_idx -= 1
                        if match_start - start_idx > 100:
                            break
                            
                    end_idx = match_end
                    while end_idx < len(text):
                        char = text[end_idx]
                        if char in ('.', '\n', '!', '?'):
                            end_idx += 1
                            break
                        end_idx += 1
                        if end_idx - match_end > 100:
                            break
                            
                    evidence_snippet = text[start_idx:end_idx].strip()
                    evidence_snippet = re.sub(r'\s+', ' ', evidence_snippet)
                    evidence_sentence = evidence_snippet
                    break # Matched this term boundary-safely, stop searching
            
            if matched:
                break # Matched one of the terms for this skill, stop trying other aliases
                
        if matched:
            ResumeSkillDetection.objects.create(
                resume=resume_instance,
                skill=skill,
                evidence=evidence_sentence or f"Mentioned in resume: {skill.name}",
                confidence=confidence,
                status=ResumeSkillDetection.Status.DETECTED
            )
