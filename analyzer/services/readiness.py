from decimal import Decimal
from profiles.models import Project, Resume, Experience, Certification
from analyzer.models import Analysis

def calculate_project_strength(student_profile) -> Decimal:
    """
    Calculate Project Strength component score (0-100) based on actual student projects.
    For each project (up to 2):
      - Base points: 20
      - Description present: +15
      - Technologies list present: +15
    """
    projects = Project.objects.filter(student=student_profile)[:2]
    if not projects.exists():
        return Decimal('0.00')
        
    total_score = Decimal('0.00')
    for proj in projects:
        proj_score = Decimal('20.00')
        if proj.description.strip():
            proj_score += Decimal('15.00')
        if proj.technologies.strip():
            proj_score += Decimal('15.00')
        total_score += proj_score
        
    return min(max(total_score, Decimal('0.00')), Decimal('100.00'))


def calculate_resume_completeness(student_profile) -> Decimal:
    """
    Calculate Resume Completeness component score (0-100) based on resume presence and parsing.
    If no resume exists: 0.
    If resume exists: 50.
    If resume is processed successfully: 100.
    """
    resume = Resume.objects.filter(student=student_profile).first()
    if not resume:
        return Decimal('0.00')
        
    if resume.processing_status == Resume.ProcessingStatus.PROCESSED:
        return Decimal('100.00')
    else:
        return Decimal('50.00')


def calculate_experience_score(student_profile) -> Decimal:
    """
    Calculate Experience component score (0-100) based on actual student experience data.
    For each experience (up to 2):
      - Base points: 20
      - Description present: +15
      - Skills used present: +15
    """
    experiences = Experience.objects.filter(student=student_profile)[:2]
    if not experiences.exists():
        return Decimal('0.00')
        
    total_score = Decimal('0.00')
    for exp in experiences:
        exp_score = Decimal('20.00')
        if exp.description.strip():
            exp_score += Decimal('15.00')
        if exp.skills_used.strip():
            exp_score += Decimal('15.00')
        total_score += exp_score
        
    return min(max(total_score, Decimal('0.00')), Decimal('100.00'))


def calculate_certification_score(student_profile) -> Decimal:
    """
    Calculate Certification component score (0-100) based on actual student certifications.
    For each certification (up to 2):
      - Base points: 20
      - Issuing organization present: +15
      - Credential URL present: +15
    """
    certs = Certification.objects.filter(student=student_profile)[:2]
    if not certs.exists():
        return Decimal('0.00')
        
    total_score = Decimal('0.00')
    for cert in certs:
        cert_score = Decimal('20.00')
        if cert.issuing_organization.strip():
            cert_score += Decimal('15.00')
        if cert.credential_url.strip():
            cert_score += Decimal('15.00')
        total_score += cert_score
        
    return min(max(total_score, Decimal('0.00')), Decimal('100.00'))


def calculate_roadmap_progress(analysis) -> Decimal:
    """
    Calculate Roadmap Progress component score (0-100) based on actual completed items.
    If no roadmap exists, returns 0.00.
    """
    if not analysis:
        return Decimal('0.00')
    
    roadmap = getattr(analysis, 'roadmap', None)
    if not roadmap:
        return Decimal('0.00')
        
    items = roadmap.items.all()
    if not items.exists():
        return Decimal('0.00')
        
    from analyzer.models import Progress
    completed = items.filter(progress__status=Progress.Status.COMPLETED).count()
    return (Decimal(completed) / Decimal(items.count()) * Decimal('100.00')).quantize(Decimal('0.01'))


def calculate_career_readiness(student_profile, job_role) -> dict:
    """
    Build the Platform Career Readiness Score combining multiple components:
    Skill Match: 40%, Project Strength: 20%, Resume Completeness: 15%,
    Experience: 10%, Certifications: 5%, Roadmap Progress: 10%
    """
    # 1. Skill Match Score
    analysis = Analysis.objects.filter(student=student_profile, target_role=job_role).first()
    skill_match = analysis.skill_match_score if analysis else Decimal('0.00')
    
    # 2. Components
    project = calculate_project_strength(student_profile)
    resume = calculate_resume_completeness(student_profile)
    experience = calculate_experience_score(student_profile)
    cert = calculate_certification_score(student_profile)
    roadmap = calculate_roadmap_progress(analysis)
    
    # Validation / bounds capping
    def cap(val):
        return min(max(Decimal(val), Decimal('0.00')), Decimal('100.00'))
        
    skill_match = cap(skill_match)
    project = cap(project)
    resume = cap(resume)
    experience = cap(experience)
    cert = cap(cert)
    roadmap = cap(roadmap)
    
    # Apply weights
    skill_match_contrib = (skill_match * Decimal('0.40')).quantize(Decimal('0.01'))
    project_contrib = (project * Decimal('0.20')).quantize(Decimal('0.01'))
    resume_contrib = (resume * Decimal('0.15')).quantize(Decimal('0.01'))
    experience_contrib = (experience * Decimal('0.10')).quantize(Decimal('0.01'))
    cert_contrib = (cert * Decimal('0.05')).quantize(Decimal('0.01'))
    roadmap_contrib = (roadmap * Decimal('0.10')).quantize(Decimal('0.01'))
    
    career_readiness = (
        skill_match_contrib +
        project_contrib +
        resume_contrib +
        experience_contrib +
        cert_contrib +
        roadmap_contrib
    ).quantize(Decimal('0.01'))
    
    # Save back to Analysis record if it exists
    if analysis:
        analysis.project_strength = project
        analysis.resume_completeness = resume
        analysis.experience_score = experience
        analysis.certification_score = cert
        analysis.roadmap_progress = roadmap
        analysis.career_readiness_score = career_readiness
        analysis.save()
        
    return {
        'skill_match': skill_match,
        'skill_match_weight': 40,
        'skill_match_contribution': skill_match_contrib,
        
        'project_strength': project,
        'project_strength_weight': 20,
        'project_strength_contribution': project_contrib,
        
        'resume_completeness': resume,
        'resume_completeness_weight': 15,
        'resume_completeness_contribution': resume_contrib,
        
        'experience': experience,
        'experience_weight': 10,
        'experience_contribution': experience_contrib,
        
        'certification': cert,
        'certification_weight': 5,
        'certification_contribution': cert_contrib,
        
        'roadmap_progress': roadmap,
        'roadmap_progress_weight': 10,
        'roadmap_progress_contribution': roadmap_contrib,
        
        'career_readiness': career_readiness
    }
