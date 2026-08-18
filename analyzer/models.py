from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from jobs.models import JobRole, Skill
from profiles.models import SkillLevel, StudentProfile


SCORE_VALIDATORS = [MinValueValidator(0), MaxValueValidator(100)]


class Analysis(models.Model):
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='analyses')
    target_role = models.ForeignKey(JobRole, on_delete=models.PROTECT, related_name='analyses')
    skill_match_score = models.DecimalField(max_digits=5, decimal_places=2, default=0, validators=SCORE_VALIDATORS)
    project_strength = models.DecimalField(max_digits=5, decimal_places=2, default=0, validators=SCORE_VALIDATORS)
    resume_completeness = models.DecimalField(max_digits=5, decimal_places=2, default=0, validators=SCORE_VALIDATORS)
    experience_score = models.DecimalField(max_digits=5, decimal_places=2, default=0, validators=SCORE_VALIDATORS)
    certification_score = models.DecimalField(max_digits=5, decimal_places=2, default=0, validators=SCORE_VALIDATORS)
    roadmap_progress = models.DecimalField(max_digits=5, decimal_places=2, default=0, validators=SCORE_VALIDATORS)
    career_readiness_score = models.DecimalField(max_digits=5, decimal_places=2, default=0, validators=SCORE_VALIDATORS)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.student} - {self.target_role}'


class SkillGap(models.Model):
    class CurrentLevel(models.IntegerChoices):
        NONE = 0, 'None'
        BEGINNER = SkillLevel.BEGINNER, 'Beginner'
        INTERMEDIATE = SkillLevel.INTERMEDIATE, 'Intermediate'
        ADVANCED = SkillLevel.ADVANCED, 'Advanced'

    class Importance(models.TextChoices):
        HIGH = 'high', 'High'
        MEDIUM = 'medium', 'Medium'
        LOW = 'low', 'Low'

    class Priority(models.TextChoices):
        CRITICAL = 'critical', 'Critical'
        HIGH = 'high', 'High'
        MEDIUM = 'medium', 'Medium'
        LOW = 'low', 'Low'

    class Status(models.TextChoices):
        STRONG = 'strong', 'Strong'
        GOOD = 'good', 'Good'
        NEEDS_IMPROVEMENT = 'needs_improvement', 'Needs Improvement'
        MISSING = 'missing', 'Missing'

    analysis = models.ForeignKey(Analysis, on_delete=models.CASCADE, related_name='skill_gaps')
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name='skill_gaps')
    current_level = models.PositiveSmallIntegerField(choices=CurrentLevel.choices)
    required_level = models.PositiveSmallIntegerField(choices=SkillLevel.choices)
    gap_size = models.PositiveSmallIntegerField(default=0)
    importance = models.CharField(max_length=10, choices=Importance.choices)
    priority = models.CharField(max_length=10, choices=Priority.choices)
    status = models.CharField(max_length=20, choices=Status.choices)
    reason = models.TextField(blank=True)
    recommended_action = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['priority', 'skill__name']
        constraints = [models.UniqueConstraint(fields=['analysis', 'skill'], name='unique_analysis_skill_gap')]

    def __str__(self):
        return f'{self.analysis}: {self.skill}'


class Roadmap(models.Model):
    analysis = models.OneToOneField(Analysis, on_delete=models.CASCADE, related_name='roadmap')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    duration_weeks = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title


class RoadmapItem(models.Model):
    roadmap = models.ForeignKey(Roadmap, on_delete=models.CASCADE, related_name='items')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    week_number = models.PositiveSmallIntegerField()
    skill = models.ForeignKey(Skill, on_delete=models.SET_NULL, null=True, blank=True, related_name='roadmap_items')
    order = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order']
        constraints = [models.UniqueConstraint(fields=['roadmap', 'order'], name='unique_roadmap_item_order')]

    def __str__(self):
        return f'Week {self.week_number}: {self.title}'


class Progress(models.Model):
    class Status(models.TextChoices):
        NOT_STARTED = 'not_started', 'Not Started'
        IN_PROGRESS = 'in_progress', 'In Progress'
        COMPLETED = 'completed', 'Completed'

    roadmap_item = models.OneToOneField(RoadmapItem, on_delete=models.CASCADE, related_name='progress')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NOT_STARTED)
    completion_percentage = models.PositiveSmallIntegerField(default=0, validators=SCORE_VALIDATORS)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['roadmap_item__order']

    def __str__(self):
        return f'{self.roadmap_item}: {self.get_status_display()}'


class ResumeSkillDetection(models.Model):
    class Status(models.TextChoices):
        DETECTED = 'detected', 'Detected'
        CONFIRMED = 'confirmed', 'Confirmed'
        REJECTED = 'rejected', 'Rejected'

    resume = models.ForeignKey('profiles.Resume', on_delete=models.CASCADE, related_name='detections')
    skill = models.ForeignKey('jobs.Skill', on_delete=models.CASCADE, related_name='resume_detections')
    evidence = models.TextField(blank=True)
    confidence = models.CharField(max_length=20, default='high')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DETECTED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['skill__name']
        constraints = [
            models.UniqueConstraint(fields=['resume', 'skill'], name='unique_resume_skill_detection')
        ]

    def __str__(self):
        return f'{self.resume.original_filename} - {self.skill.name} ({self.status})'


class RecommendedProject(models.Model):
    class Difficulty(models.TextChoices):
        BEGINNER = 'beginner', 'Beginner'
        INTERMEDIATE = 'intermediate', 'Intermediate'
        ADVANCED = 'advanced', 'Advanced'

    title = models.CharField(max_length=200, unique=True)
    slug = models.SlugField(max_length=200, unique=True)
    short_description = models.TextField()
    detailed_description = models.TextField()
    problem_statement = models.TextField()
    difficulty = models.CharField(max_length=20, choices=Difficulty.choices, default=Difficulty.BEGINNER)
    estimated_duration_weeks = models.PositiveSmallIntegerField(default=2)
    expected_outcome = models.TextField()
    technology_stack = models.CharField(max_length=250)
    is_active = models.BooleanField(default=True)
    skills = models.ManyToManyField('jobs.Skill', related_name='recommended_projects')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['title']

    def __str__(self):
        return self.title


