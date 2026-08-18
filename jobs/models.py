from django.db import models

from profiles.models import SkillLevel


class Skill(models.Model):
    class Category(models.TextChoices):
        PROGRAMMING_LANGUAGE = 'programming_language', 'Programming Language'
        BACKEND = 'backend', 'Backend'
        DATABASE = 'database', 'Database'
        DATA = 'data', 'Data'
        AI_ML = 'ai_ml', 'AI/ML'
        DEVOPS = 'devops', 'DevOps'
        TOOLS = 'tools', 'Tools'
        OTHER = 'other', 'Other'

    name = models.CharField(max_length=100, unique=True)
    category = models.CharField(max_length=30, choices=Category.choices)
    description = models.TextField(blank=True)
    aliases = models.TextField(blank=True, help_text="Comma-separated aliases for skill detection.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['category', 'name']

    def __str__(self):
        return self.name


class JobRole(models.Model):
    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class JobRoleSkill(models.Model):
    class Importance(models.TextChoices):
        HIGH = 'high', 'High'
        MEDIUM = 'medium', 'Medium'
        LOW = 'low', 'Low'

    job_role = models.ForeignKey(JobRole, on_delete=models.CASCADE, related_name='required_skills')
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name='job_role_requirements')
    importance = models.CharField(max_length=10, choices=Importance.choices)
    required_level = models.PositiveSmallIntegerField(choices=SkillLevel.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['job_role__name', 'skill__name']
        constraints = [models.UniqueConstraint(fields=['job_role', 'skill'], name='unique_job_role_skill')]

    def __str__(self):
        return f'{self.job_role}: {self.skill}'
