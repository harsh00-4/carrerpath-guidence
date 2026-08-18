from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from profiles.views import get_current_profile

from .forms import StudentSkillForm
from profiles.models import StudentSkill
from .models import JobRole


@login_required
def skill_list(request):
    profile = get_current_profile(request.user)
    return render(request, 'jobs/skill_list.html', {'skills': profile.student_skills.select_related('skill')})


@login_required
def skill_add(request):
    profile = get_current_profile(request.user)
    form = StudentSkillForm(request.POST or None, student=profile)
    if request.method == 'POST' and form.is_valid():
        entry = form.save(commit=False)
        entry.student = profile
        entry.source = StudentSkill.Source.MANUAL
        entry.save()
        messages.success(request, 'Skill added to your profile.')
        return redirect('jobs:skill_list')
    return render(request, 'jobs/skill_form.html', {'form': form, 'title': 'Add skill'})


@login_required
def skill_edit(request, pk):
    profile = get_current_profile(request.user)
    entry = get_object_or_404(StudentSkill, pk=pk, student=profile)
    form = StudentSkillForm(request.POST or None, instance=entry, student=profile)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Skill level updated.')
        return redirect('jobs:skill_list')
    return render(request, 'jobs/skill_form.html', {'form': form, 'title': 'Edit skill'})


@login_required
def skill_delete(request, pk):
    profile = get_current_profile(request.user)
    entry = get_object_or_404(StudentSkill, pk=pk, student=profile)
    if request.method == 'POST':
        entry.delete()
        messages.success(request, 'Skill removed from your profile.')
        return redirect('jobs:skill_list')
    return render(request, 'jobs/skill_confirm_delete.html', {'entry': entry})


@login_required
def role_list(request):
    return render(request, 'jobs/role_list.html', {'roles': JobRole.objects.filter(is_active=True)})
