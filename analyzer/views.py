from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction

from profiles.models import StudentProfile, StudentSkill
from jobs.models import JobRole, JobRoleSkill
from .models import Analysis, SkillGap, RecommendedProject
from .services.scoring import analyze_student_against_role
from .services.project_recommender import recommend_projects

def get_current_profile(user):
    return get_object_or_404(StudentProfile, user=user)

@login_required
def skill_analysis(request):
    profile = get_current_profile(request.user)
    target_role = profile.target_role
    
    if not target_role:
        roles = JobRole.objects.all()
        return render(request, 'analyzer/skill_analysis.html', {
            'profile': profile,
            'target_role': None,
            'roles': roles,
        })
        
    # Retrieve latest analysis for this role
    analysis = Analysis.objects.filter(student=profile, target_role=target_role).first()
    
    context = {
        'profile': profile,
        'target_role': target_role,
        'analysis': analysis,
        'roles': JobRole.objects.all(),
    }
    
    if analysis:
        # Sort gaps by priority: Critical -> High -> Medium -> Low
        priority_order = {
            SkillGap.Priority.CRITICAL: 0,
            SkillGap.Priority.HIGH: 1,
            SkillGap.Priority.MEDIUM: 2,
            SkillGap.Priority.LOW: 3
        }
        all_gaps = list(analysis.skill_gaps.all())
        gaps_sorted = sorted(all_gaps, key=lambda g: (priority_order.get(g.priority, 4), g.skill.name))
        
        # Categorize
        matched = [g for g in all_gaps if g.status == SkillGap.Status.STRONG]
        weak = [g for g in all_gaps if g.status in (SkillGap.Status.GOOD, SkillGap.Status.NEEDS_IMPROVEMENT)]
        missing = [g for g in all_gaps if g.status == SkillGap.Status.MISSING]
        
        # Calculate points breakdown for explainability
        IMPORTANCE_WEIGHTS = {
            'high': 3,
            'medium': 2,
            'low': 1,
        }
        total_points = sum(IMPORTANCE_WEIGHTS.get(g.importance, 1) for g in all_gaps)
        matched_points = sum(IMPORTANCE_WEIGHTS.get(g.importance, 1) for g in matched)
        
        # Calculate career readiness
        from .services.readiness import calculate_career_readiness
        readiness = calculate_career_readiness(profile, target_role)
        
        career_readiness = readiness['career_readiness']
        if career_readiness >= 90:
            band = "Very Strong Preparation"
        elif career_readiness >= 75:
            band = "Strong Preparation"
        elif career_readiness >= 60:
            band = "Developing"
        elif career_readiness >= 40:
            band = "Early Development"
        else:
            band = "Needs Significant Development"
            
        context.update({
            'matched_skills': matched,
            'weak_skills': weak,
            'missing_skills': missing,
            'gaps_sorted': gaps_sorted,
            'total_points': total_points,
            'matched_points': matched_points,
            'readiness': readiness,
            'readiness_band': band,
        })
        
    return render(request, 'analyzer/skill_analysis.html', context)


@login_required
@transaction.atomic
def run_skill_analysis(request):
    if request.method != 'POST':
        return redirect('analyzer:skill_analysis')
        
    profile = get_current_profile(request.user)
    target_role = profile.target_role
    if not target_role:
        messages.error(request, "Please select a target career role before running your skill analysis.")
        return redirect('analyzer:skill_analysis')
        
    # Check if there are configured requirements for the selected role
    if not JobRoleSkill.objects.filter(job_role=target_role).exists():
        messages.warning(request, f"This role '{target_role.name}' does not have any configured skill requirements.")
        return redirect('analyzer:skill_analysis')
        
    # Check if student has confirmed skills
    if not StudentSkill.objects.filter(student=profile).exists():
        messages.warning(request, "Please add or confirm some skills before running your analysis.")
        return redirect('analyzer:skill_analysis')
        
    # Run comparison
    analyze_student_against_role(profile, target_role)
    messages.success(request, "Skill analysis calculated successfully.")
    return redirect('analyzer:skill_analysis')


@login_required
def select_target_role(request):
    if request.method != 'POST':
        return redirect('analyzer:skill_analysis')
        
    profile = get_current_profile(request.user)
    role_id = request.POST.get('target_role')
    
    if not role_id:
        messages.error(request, "Please select a target role.")
        return redirect('analyzer:skill_analysis')
        
    role = get_object_or_404(JobRole, id=role_id)
    profile.target_role = role
    profile.save()
    
    messages.success(request, f"Target career role updated to: {role.name}")
    return redirect('analyzer:skill_analysis')


@login_required
def career_roadmap(request):
    profile = get_current_profile(request.user)
    target_role = profile.target_role
    
    if not target_role:
        messages.warning(request, "Select a target career role to analyze your skill readiness.")
        return redirect('analyzer:skill_analysis')
        
    analysis = Analysis.objects.filter(student=profile, target_role=target_role).first()
    if not analysis:
        messages.warning(request, "No active career analysis was found. Please complete your skill analysis first.")
        return redirect('analyzer:skill_analysis')
        
    roadmap = getattr(analysis, 'roadmap', None)
    compiled_items = []
    
    if roadmap:
        from .services.roadmap import SKILL_METADATA
        items = roadmap.items.all().select_related('skill', 'progress')
        for item in items:
            meta = SKILL_METADATA.get(item.skill.name, {
                'objective': f"Understand core principles and applications of {item.skill.name}.",
                'task': f"Build a practical exercise utilizing {item.skill.name}.",
                'outcome': f"Can demonstrate basic competence in {item.skill.name}."
            })
            compiled_items.append({
                'id': item.id,
                'title': item.title,
                'description': item.description,
                'week_number': item.week_number,
                'skill': item.skill,
                'objective': meta['objective'],
                'task': meta['task'],
                'outcome': meta['outcome'],
                'status_display': item.progress.get_status_display(),
                'status': item.progress.status,
                'completion_percentage': item.progress.completion_percentage,
            })
            
    return render(request, 'analyzer/roadmap_detail.html', {
        'profile': profile,
        'target_role': target_role,
        'analysis': analysis,
        'roadmap': roadmap,
        'items': compiled_items,
    })


@login_required
@transaction.atomic
def generate_career_roadmap(request):
    if request.method != 'POST':
        return redirect('analyzer:career_roadmap')
        
    profile = get_current_profile(request.user)
    target_role = profile.target_role
    if not target_role:
        messages.error(request, "Please select a target career role before running roadmap generation.")
        return redirect('analyzer:skill_analysis')
        
    analysis = Analysis.objects.filter(student=profile, target_role=target_role).first()
    if not analysis:
        messages.error(request, "No active career analysis was found. Please complete your skill analysis first.")
        return redirect('analyzer:skill_analysis')
        
    from .services.roadmap import generate_roadmap
    generate_roadmap(profile, target_role, analysis)
    
    messages.success(request, "Career roadmap generated successfully.")
    return redirect('analyzer:career_roadmap')


@login_required
@transaction.atomic
def update_roadmap_item(request, pk):
    if request.method != 'POST':
        return redirect('analyzer:career_roadmap')
        
    profile = get_current_profile(request.user)
    from .models import RoadmapItem
    from .services.roadmap import update_roadmap_item_progress
    
    item = get_object_or_404(RoadmapItem, pk=pk, roadmap__analysis__student=profile)
    progress_val = request.POST.get('progress')
    
    if progress_val is None or progress_val.strip() == '':
        messages.error(request, "Progress value is required.")
        return redirect('analyzer:career_roadmap')
        
    try:
        percentage = int(progress_val)
        update_roadmap_item_progress(item, percentage)
        messages.success(request, f"Progress updated for '{item.title}' to {percentage}%.")
    except ValueError as e:
        messages.error(request, str(e))
    except Exception as e:
        messages.error(request, "An unexpected error occurred while updating progress.")
        
    return redirect('analyzer:career_roadmap')


@login_required
def project_recommendations(request):
    profile = get_current_profile(request.user)
    target_role = profile.target_role
    if not target_role:
        messages.warning(request, "Select a target career role to see project recommendations.")
        return redirect('analyzer:skill_analysis')
    recommendations = recommend_projects(profile, target_role)
    context = {
        'profile': profile,
        'target_role': target_role,
        'recommendations': recommendations,
    }
    return render(request, 'analyzer/project_list.html', context)

@login_required
def project_detail(request, slug):
    profile = get_current_profile(request.user)
    target_role = profile.target_role
    if not target_role:
        messages.warning(request, "Select a target career role to view project details.")
        return redirect('analyzer:skill_analysis')
    # Verify the project is part of the user's recommendations
    recommended = recommend_projects(profile, target_role)
    if not any(rec['project'].slug == slug for rec in recommended):
        messages.warning(request, "You are not authorized to view this project detail.")
        return redirect('analyzer:project_recommendations')
    project = get_object_or_404(RecommendedProject, slug=slug, is_active=True)
    context = {
        'profile': profile,
        'project': project,
    }
    return render(request, 'analyzer/project_detail.html', context)
