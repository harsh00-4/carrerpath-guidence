from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.contrib.admin.sites import site
from jobs.models import Skill, JobRole, JobRoleSkill
from profiles.models import StudentProfile, StudentSkill, SkillLevel

User = get_user_model()

class Phase6VerificationTests(TestCase):
    def setUp(self):
        # Create test users and profiles
        self.user1 = User.objects.create_user(username='student1@example.com', email='student1@example.com', password='Password123!')
        self.profile1 = StudentProfile.objects.create(user=self.user1, full_name='Student One')
        
        self.user2 = User.objects.create_user(username='student2@example.com', email='student2@example.com', password='Password123!')
        self.profile2 = StudentProfile.objects.create(user=self.user2, full_name='Student Two')
        
        # Create test skills
        self.skill_python = Skill.objects.create(name='Python', category=Skill.Category.PROGRAMMING_LANGUAGE, description='Python programming')
        self.skill_django = Skill.objects.create(name='Django', category=Skill.Category.BACKEND, description='Django framework')
        self.skill_sql = Skill.objects.create(name='SQL', category=Skill.Category.DATABASE, description='Structured Query Language')
        
        # Create test job role
        self.role_developer = JobRole.objects.create(name='Python Developer', description='Develops python apps')
        
        # Create test job role skill requirement
        self.req_python = JobRoleSkill.objects.create(
            job_role=self.role_developer,
            skill=self.skill_python,
            importance=JobRoleSkill.Importance.HIGH,
            required_level=SkillLevel.ADVANCED
        )

    def test_student_skills_crud_and_access_control(self):
        # 1. Verify student skills can be viewed (initially empty)
        self.client.force_login(self.user1)
        response = self.client.get(reverse('jobs:skill_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '0 skills in your profile.')
        
        # 2. Student can add their own skill
        response = self.client.post(reverse('jobs:skill_add'), {
            'skill': self.skill_python.id,
            'skill_level': SkillLevel.INTERMEDIATE
        })
        self.assertRedirects(response, reverse('jobs:skill_list'))
        self.assertEqual(StudentSkill.objects.filter(student=self.profile1).count(), 1)
        user1_skill = StudentSkill.objects.get(student=self.profile1, skill=self.skill_python)
        self.assertEqual(user1_skill.skill_level, SkillLevel.INTERMEDIATE)
        self.assertEqual(user1_skill.source, StudentSkill.Source.MANUAL)
        
        # 3. Student can edit their own skill
        response = self.client.post(reverse('jobs:skill_edit', args=[user1_skill.pk]), {
            'skill': self.skill_python.id,
            'skill_level': SkillLevel.ADVANCED
        })
        self.assertRedirects(response, reverse('jobs:skill_list'))
        user1_skill.refresh_from_db()
        self.assertEqual(user1_skill.skill_level, SkillLevel.ADVANCED)
        
        # 5. Student cannot access another student's skills
        self.client.force_login(self.user2)
        
        # User 2 tries to edit User 1's skill
        response = self.client.post(reverse('jobs:skill_edit', args=[user1_skill.pk]), {
            'skill': self.skill_python.id,
            'skill_level': SkillLevel.BEGINNER
        })
        self.assertEqual(response.status_code, 404)
        
        # User 2 tries to delete User 1's skill
        response = self.client.post(reverse('jobs:skill_delete', args=[user1_skill.pk]))
        self.assertEqual(response.status_code, 404)
        
        # 4. Student can remove their own skill
        self.client.force_login(self.user1)
        response = self.client.post(reverse('jobs:skill_delete', args=[user1_skill.pk]))
        self.assertRedirects(response, reverse('jobs:skill_list'))
        self.assertEqual(StudentSkill.objects.filter(student=self.profile1).count(), 0)

    def test_duplicate_student_skill_prevention(self):
        # 6. Duplicate student-skill entries are prevented
        StudentSkill.objects.create(student=self.profile1, skill=self.skill_python, skill_level=SkillLevel.BEGINNER)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                StudentSkill.objects.create(student=self.profile1, skill=self.skill_python, skill_level=SkillLevel.INTERMEDIATE)

    def test_skill_levels_work(self):
        # 7. Skill levels work (Beginner, Intermediate, Advanced)
        self.assertEqual(SkillLevel.BEGINNER, 1)
        self.assertEqual(SkillLevel.INTERMEDIATE, 2)
        self.assertEqual(SkillLevel.ADVANCED, 3)
        
        skill_entry = StudentSkill.objects.create(student=self.profile1, skill=self.skill_python, skill_level=SkillLevel.BEGINNER)
        self.assertEqual(skill_entry.get_skill_level_display(), 'Beginner')
        
        skill_entry.skill_level = SkillLevel.INTERMEDIATE
        skill_entry.save()
        self.assertEqual(skill_entry.get_skill_level_display(), 'Intermediate')
        
        skill_entry.skill_level = SkillLevel.ADVANCED
        skill_entry.save()
        self.assertEqual(skill_entry.get_skill_level_display(), 'Advanced')

    def test_job_roles_and_requirements(self):
        # 8. Job roles exist in the database
        self.assertTrue(JobRole.objects.filter(name='Python Developer').exists())
        
        # 9. Required job-role skills exist
        role = JobRole.objects.get(name='Python Developer')
        self.assertTrue(role.required_skills.filter(skill=self.skill_python).exists())
        
        # 10. Importance values work: High, Medium, Low
        self.assertEqual(JobRoleSkill.Importance.HIGH, 'high')
        self.assertEqual(JobRoleSkill.Importance.MEDIUM, 'medium')
        self.assertEqual(JobRoleSkill.Importance.LOW, 'low')
        
        # 11. Required skill levels work
        req = role.required_skills.get(skill=self.skill_python)
        self.assertEqual(req.required_level, SkillLevel.ADVANCED)

    def test_duplicate_job_role_and_combination_prevention(self):
        # 12. Duplicate job roles are prevented
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                JobRole.objects.create(name='Python Developer')
            
        # 13. Duplicate JobRole + Skill combinations are prevented
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                JobRoleSkill.objects.create(
                    job_role=self.role_developer,
                    skill=self.skill_python,
                    importance=JobRoleSkill.Importance.MEDIUM,
                    required_level=SkillLevel.BEGINNER
                )

    def test_django_admin_registration(self):
        # 14, 15, 16. Django Admin registration check
        self.assertIn(Skill, site._registry)
        self.assertIn(JobRole, site._registry)
        self.assertIn(JobRoleSkill, site._registry)
        self.assertIn(StudentSkill, site._registry)

    def test_seed_command_idempotency(self):
        # 17. Seed command exists
        # 18. Seed command is idempotent and does not create duplicates
        # Clear existing to check seed command behavior from clean state
        JobRoleSkill.objects.all().delete()
        JobRole.objects.all().delete()
        Skill.objects.all().delete()
        
        call_command('seed_data')
        skills_count_1 = Skill.objects.count()
        roles_count_1 = JobRole.objects.count()
        reqs_count_1 = JobRoleSkill.objects.count()
        
        # Run again
        call_command('seed_data')
        self.assertEqual(Skill.objects.count(), skills_count_1)
        self.assertEqual(JobRole.objects.count(), roles_count_1)
        self.assertEqual(JobRoleSkill.objects.count(), reqs_count_1)
