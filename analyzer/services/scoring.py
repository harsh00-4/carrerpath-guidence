from decimal import Decimal
from profiles.models import StudentSkill, SkillLevel
from jobs.models import JobRoleSkill, Skill
from analyzer.models import Analysis, SkillGap

def analyze_student_against_role(student_profile, job_role) -> Analysis:
    """
    Core analytical engine that compares student's confirmed skills with job role requirements.
    Calculates Skill Match Score and generates explainable SkillGap records.
    """
    # 1. Fetch all requirements for the target role
    requirements = JobRoleSkill.objects.filter(job_role=job_role).select_related('skill')
    
    # 2. Fetch all confirmed student skills
    # Respecting the Phase 8 confirmation architecture: only CONFIRMED / manually entered skills count.
    # From StudentSkill model, all entries are considered confirmed (since unconfirmed resume detections 
    # only live in ResumeSkillDetection model and are not written to StudentSkill until confirmed).
    student_skills = {ss.skill_id: ss for ss in StudentSkill.objects.filter(student=student_profile).select_related('skill')}
    
    total_required_weight = 0
    matched_weight = 0
    
    # We will temporarily collect data to save in bulk or in step
    gap_data = []
    
    # Importance weights mapping
    IMPORTANCE_WEIGHTS = {
        JobRoleSkill.Importance.HIGH: 3,
        JobRoleSkill.Importance.MEDIUM: 2,
        JobRoleSkill.Importance.LOW: 1,
    }
    
    for req in requirements:
        weight = IMPORTANCE_WEIGHTS.get(req.importance, 1)
        total_required_weight += weight
        
        # Check if student has this skill
        ss = student_skills.get(req.skill.id)
        current_lvl = ss.skill_level if ss else 0
        req_lvl = req.required_level
        
        # gap_size = max(required_level - current_level, 0)
        gap = max(req_lvl - current_lvl, 0)
        
        # Calculate matching points: current_level >= required_level -> full match points
        is_matched = current_lvl >= req_lvl
        if is_matched:
            matched_weight += weight
            
        # Determine status (STRONG, GOOD, NEEDS_IMPROVEMENT, MISSING)
        if current_lvl == 0:
            status = SkillGap.Status.MISSING
        elif current_lvl >= req_lvl:
            status = SkillGap.Status.STRONG
        elif current_lvl == req_lvl - 1:
            status = SkillGap.Status.GOOD
        else:
            status = SkillGap.Status.NEEDS_IMPROVEMENT
            
        # Determine gap priority (CRITICAL, HIGH, MEDIUM, LOW)
        if req.importance == JobRoleSkill.Importance.HIGH and current_lvl == 0:
            priority = SkillGap.Priority.CRITICAL
        elif req.importance == JobRoleSkill.Importance.HIGH and gap >= 2:
            priority = SkillGap.Priority.HIGH
        elif req.importance == JobRoleSkill.Importance.HIGH and gap == 1:
            priority = SkillGap.Priority.MEDIUM
        elif req.importance == JobRoleSkill.Importance.MEDIUM and gap > 0:
            priority = SkillGap.Priority.MEDIUM
        else:
            priority = SkillGap.Priority.LOW
            
        # Generate Explainable Reasons
        current_lvl_display = SkillLevel(current_lvl).label if current_lvl > 0 else "None"
        req_lvl_display = SkillLevel(req_lvl).label
        
        if status == SkillGap.Status.STRONG:
            reason = f"{req.skill.name} matches the required {req_lvl_display} level for this role."
        elif status == SkillGap.Status.GOOD or status == SkillGap.Status.NEEDS_IMPROVEMENT:
            reason = f"{req.skill.name} is required at {req_lvl_display} level, but your confirmed level is {current_lvl_display}."
        else:
            reason = f"{req.skill.name} is required at {req_lvl_display} level for this role but is not present in your confirmed skills."
            
        # Priority Explainability (Why it matters)
        if priority == SkillGap.Priority.CRITICAL:
            recommended_action = f"{req.skill.name} is marked Critical because it is a High-importance requirement and is currently missing."
        elif priority == SkillGap.Priority.HIGH:
            recommended_action = f"{req.skill.name} has a high priority because it is a High-importance requirement with a significant skill gap."
        elif priority == SkillGap.Priority.MEDIUM:
            if req.importance == JobRoleSkill.Importance.HIGH:
                recommended_action = f"{req.skill.name} has a medium priority because it is a High-importance requirement with a small level gap."
            else:
                recommended_action = f"{req.skill.name} has a medium priority because it is a Medium-importance requirement for this role."
        else:
            recommended_action = f"{req.skill.name} has a low priority because it is a Low-importance requirement."
            
        gap_data.append({
            'skill': req.skill,
            'current_level': current_lvl,
            'required_level': req_lvl,
            'gap_size': gap,
            'importance': req.importance,
            'priority': priority,
            'status': status,
            'reason': reason,
            'recommended_action': recommended_action,
        })
        
    # Calculate Score
    if total_required_weight > 0:
        score = ((Decimal(matched_weight) / Decimal(total_required_weight)) * Decimal('100.00')).quantize(Decimal('0.01'))
    else:
        score = Decimal('100.00').quantize(Decimal('0.01'))
        
    # Create or retrieve Analysis record
    Analysis.objects.filter(student=student_profile, target_role=job_role).delete()
    
    analysis = Analysis.objects.create(
        student=student_profile,
        target_role=job_role,
        skill_match_score=score,
        career_readiness_score=0,
    )
    
    # Save Gaps
    for gd in gap_data:
        SkillGap.objects.create(
            analysis=analysis,
            skill=gd['skill'],
            current_level=gd['current_level'],
            required_level=gd['required_level'],
            gap_size=gd['gap_size'],
            importance=gd['importance'],
            priority=gd['priority'],
            status=gd['status'],
            reason=gd['reason'],
            recommended_action=gd['recommended_action']
        )
        
    return analysis
