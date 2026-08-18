from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import StudentProfileForm, ResumeUploadForm
from .models import StudentProfile, Resume
from .services import calculate_profile_completeness


def get_current_profile(user):
    profile, _ = StudentProfile.objects.get_or_create(
        user=user,
        defaults={'full_name': user.get_full_name() or user.get_username()},
    )
    return profile


@login_required
def profile_detail(request):
    profile = get_current_profile(request.user)
    return render(
        request,
        'profiles/detail.html',
        {
            'profile': profile,
            'completeness': calculate_profile_completeness(profile),
        },
    )


@login_required
def profile_edit(request):
    profile = get_current_profile(request.user)
    if request.method == 'POST':
        form = StudentProfileForm(request.POST, instance=profile)
        if form.is_valid():
            profile = form.save()
            request.user.first_name = profile.full_name
            request.user.save(update_fields=['first_name'])
            messages.success(request, 'Your profile has been updated.')
            return redirect('profiles:detail')
    else:
        form = StudentProfileForm(instance=profile)

    return render(request, 'profiles/edit.html', {'form': form})


@login_required
def resume_detail(request):
    profile = get_current_profile(request.user)
    resume = profile.resumes.first()
    context = {'resume': resume, 'profile': profile}
    if resume:
        from analyzer.models import ResumeSkillDetection
        context['detected_skills'] = resume.detections.filter(status=ResumeSkillDetection.Status.DETECTED)
        context['confirmed_skills'] = resume.detections.filter(status=ResumeSkillDetection.Status.CONFIRMED)
        context['rejected_skills'] = resume.detections.filter(status=ResumeSkillDetection.Status.REJECTED)
        context['text_preview'] = resume.extracted_text[:1000] if resume.extracted_text else ""
    return render(request, 'profiles/resume_detail.html', context)


@login_required
def resume_upload(request):
    profile = get_current_profile(request.user)
    if request.method == 'POST':
        form = ResumeUploadForm(request.POST, request.FILES)
        if form.is_valid():
            # Replacement: Delete all existing resumes for this student (and their files)
            profile.resumes.all().delete()
            
            resume = form.save(commit=False)
            resume.student = profile
            resume.original_filename = request.FILES['file'].name
            resume.processing_status = Resume.ProcessingStatus.PENDING
            resume.extracted_text = ''
            resume.save()
            messages.success(request, 'Your resume has been uploaded successfully and is waiting for analysis.')
            return redirect('profiles:resume_detail')
    else:
        form = ResumeUploadForm()
    return render(request, 'profiles/resume_upload.html', {'form': form})


@login_required
def resume_delete(request, pk):
    profile = get_current_profile(request.user)
    resume = get_object_or_404(Resume, pk=pk, student=profile)
    if request.method == 'POST':
        resume.delete()
        messages.success(request, 'Your resume has been deleted.')
        return redirect('profiles:resume_detail')
    return render(request, 'profiles/resume_confirm_delete.html', {'resume': resume})


@login_required
def resume_analyze(request):
    if request.method != 'POST':
        return redirect('profiles:resume_detail')
        
    profile = get_current_profile(request.user)
    resume = profile.resumes.first()
    if not resume:
        messages.error(request, 'Please upload a resume first.')
        return redirect('profiles:resume_detail')
        
    from analyzer.services.resume_parser import extract_resume_text, ResumeParsingError
    from analyzer.services.skill_extractor import extract_skills_from_text
    import logging
    logger = logging.getLogger(__name__)
    
    resume.processing_status = Resume.ProcessingStatus.PROCESSING
    resume.save()
    
    try:
        text = extract_resume_text(resume.file.path)
        resume.extracted_text = text
        resume.processing_status = Resume.ProcessingStatus.PROCESSED
        resume.save()
        
        extract_skills_from_text(resume, text)
        messages.success(request, 'Resume text extracted and analyzed successfully.')
    except ResumeParsingError as e:
        resume.processing_status = Resume.ProcessingStatus.FAILED
        resume.save()
        from analyzer.models import ResumeSkillDetection
        resume.detections.all().delete()
        logger.error(f"Resume parsing error for resume {resume.id}: {str(e)}")
        messages.error(request, str(e))
    except Exception as e:
        resume.processing_status = Resume.ProcessingStatus.FAILED
        resume.save()
        from analyzer.models import ResumeSkillDetection
        resume.detections.all().delete()
        logger.error(f"Unexpected error during resume processing: {str(e)}")
        messages.error(request, "An unexpected error occurred during analysis. Please try again.")
        
    return redirect('profiles:resume_detail')


@login_required
def resume_detection_confirm(request, pk):
    if request.method != 'POST':
        return redirect('profiles:resume_detail')
        
    profile = get_current_profile(request.user)
    from analyzer.models import ResumeSkillDetection
    from .models import StudentSkill, SkillLevel
    
    detection = get_object_or_404(ResumeSkillDetection, pk=pk, resume__student=profile)
    detection.status = ResumeSkillDetection.Status.CONFIRMED
    detection.save()
    
    student_skill, created = StudentSkill.objects.get_or_create(
        student=profile,
        skill=detection.skill,
        defaults={
            'skill_level': SkillLevel.BEGINNER,
            'source': StudentSkill.Source.RESUME
        }
    )
    
    messages.success(request, f"Skill '{detection.skill.name}' confirmed and added to your profile.")
    return redirect('profiles:resume_detail')


@login_required
def resume_detection_reject(request, pk):
    if request.method != 'POST':
        return redirect('profiles:resume_detail')
        
    profile = get_current_profile(request.user)
    from analyzer.models import ResumeSkillDetection
    from .models import StudentSkill
    
    detection = get_object_or_404(ResumeSkillDetection, pk=pk, resume__student=profile)
    detection.status = ResumeSkillDetection.Status.REJECTED
    detection.save()
    
    StudentSkill.objects.filter(
        student=profile,
        skill=detection.skill,
        source=StudentSkill.Source.RESUME
    ).delete()
    
    messages.success(request, f"Skill '{detection.skill.name}' rejected.")
    return redirect('profiles:resume_detail')


