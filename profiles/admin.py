from django.contrib import admin

from .models import Certification, Education, Experience, Project, Resume, StudentProfile, StudentSkill


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'user', 'college', 'graduation_year')
    search_fields = ('full_name', 'user__username', 'user__email', 'college')


@admin.register(Education)
class EducationAdmin(admin.ModelAdmin):
    list_display = ('student', 'institution', 'degree', 'end_year')
    list_filter = ('degree',)
    search_fields = ('institution', 'student__full_name')


@admin.register(StudentSkill)
class StudentSkillAdmin(admin.ModelAdmin):
    list_display = ('student', 'skill', 'skill_level', 'source')
    list_filter = ('skill_level', 'source')
    search_fields = ('student__full_name', 'skill__name')


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('name', 'student', 'role', 'created_at')
    search_fields = ('name', 'student__full_name')


@admin.register(Certification)
class CertificationAdmin(admin.ModelAdmin):
    list_display = ('name', 'student', 'issuing_organization', 'issue_date')
    search_fields = ('name', 'student__full_name', 'issuing_organization')


@admin.register(Experience)
class ExperienceAdmin(admin.ModelAdmin):
    list_display = ('student', 'role', 'company', 'start_date', 'end_date')
    search_fields = ('student__full_name', 'company', 'role')


@admin.register(Resume)
class ResumeAdmin(admin.ModelAdmin):
    list_display = ('original_filename', 'student', 'processing_status', 'uploaded_at')
    list_filter = ('processing_status',)
    search_fields = ('original_filename', 'student__full_name')
