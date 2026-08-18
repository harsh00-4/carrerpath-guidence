from django.contrib import admin

from .models import Analysis, Progress, Roadmap, RoadmapItem, SkillGap, ResumeSkillDetection, RecommendedProject



@admin.register(Analysis)
class AnalysisAdmin(admin.ModelAdmin):
    list_display = ('student', 'target_role', 'career_readiness_score', 'created_at')
    list_filter = ('target_role',)
    search_fields = ('student__full_name', 'target_role__name')


@admin.register(SkillGap)
class SkillGapAdmin(admin.ModelAdmin):
    list_display = ('analysis', 'skill', 'status', 'priority', 'gap_size')
    list_filter = ('status', 'priority', 'importance')
    search_fields = ('skill__name', 'analysis__student__full_name')


@admin.register(Roadmap)
class RoadmapAdmin(admin.ModelAdmin):
    list_display = ('title', 'analysis', 'duration_weeks', 'created_at')
    search_fields = ('title', 'analysis__student__full_name')


@admin.register(RoadmapItem)
class RoadmapItemAdmin(admin.ModelAdmin):
    list_display = ('title', 'roadmap', 'week_number', 'skill', 'order')
    search_fields = ('title', 'roadmap__title', 'skill__name')


@admin.register(Progress)
class ProgressAdmin(admin.ModelAdmin):
    list_display = ('roadmap_item', 'status', 'completion_percentage', 'completed_at')
    list_filter = ('status',)


@admin.register(ResumeSkillDetection)
class ResumeSkillDetectionAdmin(admin.ModelAdmin):
    list_display = ('resume', 'skill', 'status', 'confidence', 'created_at')
    list_filter = ('status', 'confidence')
    search_fields = ('resume__original_filename', 'skill__name')


@admin.register(RecommendedProject)
class RecommendedProjectAdmin(admin.ModelAdmin):
    list_display = ('title', 'difficulty', 'estimated_duration_weeks', 'is_active')
    list_filter = ('difficulty', 'is_active')
    search_fields = ('title', 'technology_stack')
