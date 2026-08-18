import os
from decimal import Decimal
from django.test import TestCase, override_settings
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
import fitz
import docx

from jobs.models import Skill, JobRole, JobRoleSkill
from profiles.models import StudentProfile, StudentSkill, SkillLevel, Resume, Project, Experience, Certification
from analyzer.models import ResumeSkillDetection, Analysis, SkillGap, Roadmap, RoadmapItem, Progress
from analyzer.services.text_cleaner import clean_text
from analyzer.services.resume_parser import extract_resume_text, ResumeParsingError
from analyzer.services.skill_extractor import extract_skills_from_text

User = get_user_model()

class Phase8ResumeIntelligenceTests(TestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(username='student1@example.com', email='student1@example.com', password='Password123!')
        self.profile1 = StudentProfile.objects.create(user=self.user1, full_name='Student One')

        self.user2 = User.objects.create_user(username='student2@example.com', email='student2@example.com', password='Password123!')
        self.profile2 = StudentProfile.objects.create(user=self.user2, full_name='Student Two')
        
        # Set up skills with aliases
        self.skill_python = Skill.objects.create(name='Python', category=Skill.Category.PROGRAMMING_LANGUAGE, aliases='Python, Python 3, python')
        self.skill_postgresql = Skill.objects.create(name='PostgreSQL', category=Skill.Category.DATABASE, aliases='Postgres, postgresql, postgres')
        self.skill_drf = Skill.objects.create(name='Django REST Framework', category=Skill.Category.BACKEND, aliases='DRF, Django REST Framework, django rest framework')
        self.skill_go = Skill.objects.create(name='Go', category=Skill.Category.PROGRAMMING_LANGUAGE)
        
        # Temp file paths for tests
        self.pdf_path = "temp_test_resume.pdf"
        self.docx_path = "temp_test_resume.docx"
        self.empty_pdf_path = "temp_empty_test_resume.pdf"

    def tearDown(self):
        # Clean up temp files
        for path in (self.pdf_path, self.docx_path, self.empty_pdf_path):
            if os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass

    def test_text_cleaning(self):
        messy = "Hello \t World!   \n\n\n\n  Newline test.   ---   ---"
        cleaned = clean_text(messy)
        self.assertEqual(cleaned, "Hello World!\n\nNewline test.")

    def test_pdf_extraction(self):
        # Create a text-based PDF
        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((50, 50), "Python developer with Postgres experience.")
        doc.save(self.pdf_path)
        doc.close()

        extracted = extract_resume_text(self.pdf_path)
        self.assertIn("Python developer with Postgres experience.", extracted)

    def test_docx_extraction(self):
        # Create a DOCX
        doc = docx.Document()
        doc.add_paragraph("Python developer with Postgres experience.")
        doc.save(self.docx_path)

        extracted = extract_resume_text(self.docx_path)
        self.assertIn("Python developer with Postgres experience.", extracted)

    def test_empty_pdf_fails(self):
        # Create an empty PDF page
        doc = fitz.open()
        doc.new_page()
        doc.save(self.empty_pdf_path)
        doc.close()

        with self.assertRaises(ResumeParsingError):
            extract_resume_text(self.empty_pdf_path)

    def test_skill_detection_and_aliases(self):
        # Write text that mentions Python (canonical), Postgres (alias), DRF (alias) and Go
        text = "Experienced DRF developer working with python and Postgres. I also know Go."
        
        # Create dummy resume instance for model reference
        resume = Resume.objects.create(
            student=self.profile1,
            file=SimpleUploadedFile("dummy.pdf", b"%PDF..."),
            original_filename="dummy.pdf",
            processing_status=Resume.ProcessingStatus.PENDING
        )
        
        extract_skills_from_text(resume, text)
        
        detections = ResumeSkillDetection.objects.filter(resume=resume)
        self.assertEqual(detections.count(), 4)
        
        # Verify canonical names are matched
        detected_skills = [d.skill for d in detections]
        self.assertIn(self.skill_python, detected_skills)
        self.assertIn(self.skill_postgresql, detected_skills)
        self.assertIn(self.skill_drf, detected_skills)
        self.assertIn(self.skill_go, detected_skills)
        
        # Verify confidence
        python_det = detections.get(skill=self.skill_python)
        # python matches canonical case-insensitively -> high
        self.assertEqual(python_det.confidence, "high")
        
        postgresql_det = detections.get(skill=self.skill_postgresql)
        # Postgres matches alias -> medium
        self.assertEqual(postgresql_det.confidence, "medium")
        
        go_det = detections.get(skill=self.skill_go)
        # Go is exact match in text -> high
        self.assertEqual(go_det.confidence, "high")
        
        # Verify evidence contains matching sentence
        self.assertIn("python and Postgres", python_det.evidence)

    def test_false_positive_control(self):
        # Go should not match words like Google or going
        text = "I am going to Google. Python developer."
        resume = Resume.objects.create(
            student=self.profile1,
            file=SimpleUploadedFile("dummy.pdf", b"%PDF..."),
            original_filename="dummy.pdf",
            processing_status=Resume.ProcessingStatus.PENDING
        )
        
        extract_skills_from_text(resume, text)
        detections = ResumeSkillDetection.objects.filter(resume=resume)
        
        # Should match Python, but NOT Go!
        self.assertEqual(detections.count(), 1)
        self.assertEqual(detections.first().skill, self.skill_python)

    def test_duplicate_suppression(self):
        text = "Python, python, Python 3, Python."
        resume = Resume.objects.create(
            student=self.profile1,
            file=SimpleUploadedFile("dummy.pdf", b"%PDF..."),
            original_filename="dummy.pdf",
            processing_status=Resume.ProcessingStatus.PENDING
        )
        
        extract_skills_from_text(resume, text)
        detections = ResumeSkillDetection.objects.filter(resume=resume)
        
        # Should be exactly 1 detection for Python
        self.assertEqual(detections.count(), 1)

    def test_determinism(self):
        text = "Experienced DRF developer working with python and Postgres. I also know Go."
        resume = Resume.objects.create(
            student=self.profile1,
            file=SimpleUploadedFile("dummy.pdf", b"%PDF..."),
            original_filename="dummy.pdf",
            processing_status=Resume.ProcessingStatus.PENDING
        )
        
        # Run first time
        extract_skills_from_text(resume, text)
        det_ids_1 = sorted(list(ResumeSkillDetection.objects.values_list('skill_id', flat=True)))
        
        # Run second time
        extract_skills_from_text(resume, text)
        det_ids_2 = sorted(list(ResumeSkillDetection.objects.values_list('skill_id', flat=True)))
        
        self.assertEqual(det_ids_1, det_ids_2)

    def test_confirm_reject_and_isolation(self):
        # Create a detection
        resume = Resume.objects.create(
            student=self.profile1,
            file=SimpleUploadedFile("dummy.pdf", b"%PDF..."),
            original_filename="dummy.pdf",
            processing_status=Resume.ProcessingStatus.PENDING
        )
        
        detection = ResumeSkillDetection.objects.create(
            resume=resume,
            skill=self.skill_python,
            evidence="Python developer",
            confidence="high",
            status=ResumeSkillDetection.Status.DETECTED
        )
        
        # Student2 tries to confirm/reject Student1's detection
        self.client.force_login(self.user2)
        response = self.client.post(reverse('profiles:resume_detection_confirm', args=[detection.pk]))
        self.assertEqual(response.status_code, 404)
        
        # Student1 confirms their detection
        self.client.force_login(self.user1)
        response = self.client.post(reverse('profiles:resume_detection_confirm', args=[detection.pk]))
        self.assertRedirects(response, reverse('profiles:resume_detail'))
        
        detection.refresh_from_db()
        self.assertEqual(detection.status, ResumeSkillDetection.Status.CONFIRMED)
        
        # StudentSkill should now contain Python (source=RESUME)
        self.assertTrue(StudentSkill.objects.filter(student=self.profile1, skill=self.skill_python, source=StudentSkill.Source.RESUME).exists())
        
        # Re-confirming shouldn't cause integrity error
        response = self.client.post(reverse('profiles:resume_detection_confirm', args=[detection.pk]))
        self.assertEqual(response.status_code, 302)
        
        # Student1 rejects their detection
        response = self.client.post(reverse('profiles:resume_detection_reject', args=[detection.pk]))
        self.assertRedirects(response, reverse('profiles:resume_detail'))
        
        detection.refresh_from_db()
        self.assertEqual(detection.status, ResumeSkillDetection.Status.REJECTED)
        # StudentSkill should be deleted since source was RESUME
        self.assertFalse(StudentSkill.objects.filter(student=self.profile1, skill=self.skill_python).exists())

    def test_manual_skill_preservation_on_rejection(self):
        # Student manually adds Python with Advanced level
        StudentSkill.objects.create(
            student=self.profile1,
            skill=self.skill_python,
            skill_level=SkillLevel.ADVANCED,
            source=StudentSkill.Source.MANUAL
        )
        
        resume = Resume.objects.create(
            student=self.profile1,
            file=SimpleUploadedFile("dummy.pdf", b"%PDF..."),
            original_filename="dummy.pdf",
            processing_status=Resume.ProcessingStatus.PENDING
        )
        
        detection = ResumeSkillDetection.objects.create(
            resume=resume,
            skill=self.skill_python,
            evidence="Python developer",
            status=ResumeSkillDetection.Status.DETECTED
        )
        
        self.client.force_login(self.user1)
        
        # Confirming detection doesn't change level/source
        self.client.post(reverse('profiles:resume_detection_confirm', args=[detection.pk]))
        manual_skill = StudentSkill.objects.get(student=self.profile1, skill=self.skill_python)
        self.assertEqual(manual_skill.skill_level, SkillLevel.ADVANCED)
        self.assertEqual(manual_skill.source, StudentSkill.Source.MANUAL)
        
        # Rejecting detection does NOT delete manual skill
        self.client.post(reverse('profiles:resume_detection_reject', args=[detection.pk]))
        self.assertTrue(StudentSkill.objects.filter(student=self.profile1, skill=self.skill_python).exists())
        manual_skill.refresh_from_db()
        self.assertEqual(manual_skill.skill_level, SkillLevel.ADVANCED)

    def test_replacement_clears_old_detections(self):
        # Create resume and detection
        resume = Resume.objects.create(
            student=self.profile1,
            file=SimpleUploadedFile("dummy.pdf", b"%PDF..."),
            original_filename="dummy.pdf",
            processing_status=Resume.ProcessingStatus.PENDING
        )
        ResumeSkillDetection.objects.create(
            resume=resume,
            skill=self.skill_python,
            evidence="Python developer",
            status=ResumeSkillDetection.Status.DETECTED
        )
        
        self.assertEqual(ResumeSkillDetection.objects.count(), 1)
        
        # Upload replacement
        self.client.force_login(self.user1)
        pdf_file = SimpleUploadedFile("r2.pdf", b"%PDF-1.4 second", content_type="application/pdf")
        self.client.post(reverse('profiles:resume_upload'), {'file': pdf_file})
        
        # Previous detection must be cascade deleted since old resume was deleted
        self.assertEqual(ResumeSkillDetection.objects.count(), 0)

    def test_analyze_view_success_and_error(self):
        # Create a text-based PDF on disk to process
        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((50, 50), "Python developer with Postgres experience.")
        doc.save(self.pdf_path)
        doc.close()
        
        self.client.force_login(self.user1)
        
        # Upload a valid resume file in DB using self.pdf_path as simulated file
        with open(self.pdf_path, 'rb') as f:
            resume = Resume.objects.create(
                student=self.profile1,
                file=SimpleUploadedFile("temp_test_resume.pdf", f.read(), content_type="application/pdf"),
                original_filename="temp_test_resume.pdf",
                processing_status=Resume.ProcessingStatus.PENDING
            )
            
        # Trigger analyze view
        response = self.client.post(reverse('profiles:resume_analyze'))
        self.assertRedirects(response, reverse('profiles:resume_detail'))
        
        resume.refresh_from_db()
        self.assertEqual(resume.processing_status, Resume.ProcessingStatus.PROCESSED)
        self.assertIn("Python developer", resume.extracted_text)
        self.assertTrue(ResumeSkillDetection.objects.filter(resume=resume, skill=self.skill_python).exists())


class Phase9SkillMatchingTests(TestCase):
    def setUp(self):
        # Create users
        self.user_a = User.objects.create_user(username='student_a@example.com', email='student_a@example.com', password='Password123!')
        self.profile_a = StudentProfile.objects.create(user=self.user_a, full_name='Student A')
        
        self.user_b = User.objects.create_user(username='student_b@example.com', email='student_b@example.com', password='Password123!')
        self.profile_b = StudentProfile.objects.create(user=self.user_b, full_name='Student B')
        
        # Create target role
        self.role = JobRole.objects.create(name='Python Backend Developer')
        
        # Create skills
        self.skill_python = Skill.objects.create(name='Python', category=Skill.Category.PROGRAMMING_LANGUAGE)
        self.skill_django = Skill.objects.create(name='Django', category=Skill.Category.BACKEND)
        self.skill_rest = Skill.objects.create(name='REST API', category=Skill.Category.BACKEND)
        self.skill_postgres = Skill.objects.create(name='PostgreSQL', category=Skill.Category.DATABASE)
        self.skill_docker = Skill.objects.create(name='Docker', category=Skill.Category.DEVOPS)
        self.skill_git = Skill.objects.create(name='Git', category=Skill.Category.DEVOPS)
        
        # Set up role requirements
        # Total Required Weighted Points = 3 + 3 + 3 + 2 + 2 + 1 = 14
        JobRoleSkill.objects.create(job_role=self.role, skill=self.skill_python, importance=JobRoleSkill.Importance.HIGH, required_level=SkillLevel.ADVANCED)
        JobRoleSkill.objects.create(job_role=self.role, skill=self.skill_django, importance=JobRoleSkill.Importance.HIGH, required_level=SkillLevel.ADVANCED)
        JobRoleSkill.objects.create(job_role=self.role, skill=self.skill_rest, importance=JobRoleSkill.Importance.HIGH, required_level=SkillLevel.INTERMEDIATE)
        JobRoleSkill.objects.create(job_role=self.role, skill=self.skill_postgres, importance=JobRoleSkill.Importance.MEDIUM, required_level=SkillLevel.INTERMEDIATE)
        JobRoleSkill.objects.create(job_role=self.role, skill=self.skill_docker, importance=JobRoleSkill.Importance.MEDIUM, required_level=SkillLevel.BEGINNER)
        JobRoleSkill.objects.create(job_role=self.role, skill=self.skill_git, importance=JobRoleSkill.Importance.LOW, required_level=SkillLevel.INTERMEDIATE)

    def test_formula_scoring_and_status(self):
        # Student skills: Python (Advanced=3) and Git (Intermediate=2)
        # Matches: Python (3 pts), Git (1 pt) -> 4 / 14 * 100 = 28.57%
        StudentSkill.objects.create(student=self.profile_a, skill=self.skill_python, skill_level=SkillLevel.ADVANCED, source=StudentSkill.Source.MANUAL)
        StudentSkill.objects.create(student=self.profile_a, skill=self.skill_git, skill_level=SkillLevel.INTERMEDIATE, source=StudentSkill.Source.MANUAL)
        
        self.profile_a.target_role = self.role
        self.profile_a.save()
        
        # Run analysis
        from analyzer.services.scoring import analyze_student_against_role
        analysis = analyze_student_against_role(self.profile_a, self.role)
        
        # Test score matches formula (rounded to 2 decimal places in Decimal field)
        expected_score = round(4 / 14 * 100, 2)
        self.assertEqual(float(analysis.skill_match_score), expected_score)
        
        # Status checks
        python_gap = analysis.skill_gaps.get(skill=self.skill_python)
        self.assertEqual(python_gap.status, SkillGap.Status.STRONG)
        self.assertEqual(python_gap.gap_size, 0)
        self.assertIn("matches the required", python_gap.reason)
        
        git_gap = analysis.skill_gaps.get(skill=self.skill_git)
        self.assertEqual(git_gap.status, SkillGap.Status.STRONG)
        self.assertEqual(git_gap.gap_size, 0)
        
        django_gap = analysis.skill_gaps.get(skill=self.skill_django)
        self.assertEqual(django_gap.status, SkillGap.Status.MISSING)
        self.assertEqual(django_gap.gap_size, 3)
        self.assertEqual(django_gap.priority, SkillGap.Priority.CRITICAL)
        self.assertIn("not present in your confirmed skills", django_gap.reason)
        
        docker_gap = analysis.skill_gaps.get(skill=self.skill_docker)
        self.assertEqual(docker_gap.status, SkillGap.Status.MISSING)
        self.assertEqual(docker_gap.priority, SkillGap.Priority.MEDIUM) # Medium importance + missing

    def test_needs_improvement_partial_points(self):
        # Student skills: Python (Advanced=3) and Django (Intermediate=2 - needed Advanced=3) and Git (Intermediate=2)
        # Matches: Python (3 pts), Git (1 pt). Django does NOT match because of gap (current 2 < required 3)
        # Score remains 4 / 14 = 28.57%
        StudentSkill.objects.create(student=self.profile_a, skill=self.skill_python, skill_level=SkillLevel.ADVANCED, source=StudentSkill.Source.MANUAL)
        StudentSkill.objects.create(student=self.profile_a, skill=self.skill_django, skill_level=SkillLevel.INTERMEDIATE, source=StudentSkill.Source.MANUAL)
        StudentSkill.objects.create(student=self.profile_a, skill=self.skill_git, skill_level=SkillLevel.INTERMEDIATE, source=StudentSkill.Source.MANUAL)
        
        self.profile_a.target_role = self.role
        self.profile_a.save()
        
        from analyzer.services.scoring import analyze_student_against_role
        analysis = analyze_student_against_role(self.profile_a, self.role)
        
        expected_score = round(4 / 14 * 100, 2)
        self.assertEqual(float(analysis.skill_match_score), expected_score)
        
        django_gap = analysis.skill_gaps.get(skill=self.skill_django)
        self.assertEqual(django_gap.status, SkillGap.Status.GOOD) # Current = Required - 1
        self.assertEqual(django_gap.gap_size, 1)
        self.assertEqual(django_gap.priority, SkillGap.Priority.MEDIUM) # High importance + small gap
        self.assertIn("your confirmed level is Intermediate", django_gap.reason)

    def test_reproducibility(self):
        StudentSkill.objects.create(student=self.profile_a, skill=self.skill_python, skill_level=SkillLevel.ADVANCED, source=StudentSkill.Source.MANUAL)
        self.profile_a.target_role = self.role
        self.profile_a.save()
        
        from analyzer.services.scoring import analyze_student_against_role
        
        # First Run
        analysis1 = analyze_student_against_role(self.profile_a, self.role)
        score1 = analysis1.skill_match_score
        gaps_count_1 = analysis1.skill_gaps.count()
        
        # Second Run
        analysis2 = analyze_student_against_role(self.profile_a, self.role)
        score2 = analysis2.skill_match_score
        gaps_count_2 = analysis2.skill_gaps.count()
        
        self.assertEqual(score1, score2)
        self.assertEqual(gaps_count_1, gaps_count_2)
        self.assertEqual(Analysis.objects.filter(student=self.profile_a, target_role=self.role).count(), 1)

    def test_student_isolation(self):
        self.profile_a.target_role = self.role
        self.profile_a.save()
        
        # Run analysis to create record for Student A
        from analyzer.services.scoring import analyze_student_against_role
        analysis_a = analyze_student_against_role(self.profile_a, self.role)
        
        # Anonymous User redirect
        response = self.client.get(reverse('analyzer:skill_analysis'))
        self.assertEqual(response.status_code, 302)
        
        # Student B cannot access Student A's dashboard
        self.client.force_login(self.user_b)
        response = self.client.get(reverse('analyzer:skill_analysis'))
        # View displays B's selection (None), B has no target role
        self.assertContains(response, "Select your target career role")
        
        # Try running analysis directly without post variables
        response = self.client.post(reverse('analyzer:run_skill_analysis'))
        # Fails with warning message because B has no role selected
        self.assertRedirects(response, reverse('analyzer:skill_analysis'))

    def test_target_role_required_ux(self):
        self.client.force_login(self.user_a)
        response = self.client.get(reverse('analyzer:skill_analysis'))
        self.assertContains(response, "Select your target career role to analyze your skill readiness.")
        
        # POST to select role
        response = self.client.post(reverse('analyzer:select_target_role'), {'target_role': self.role.id})
        self.assertRedirects(response, reverse('analyzer:skill_analysis'))
        
        self.profile_a.refresh_from_db()
        self.assertEqual(self.profile_a.target_role, self.role)


class Phase10CareerReadinessTests(TestCase):
    def setUp(self):
        # Create users
        self.user_a = User.objects.create_user(username='student_a@example.com', email='student_a@example.com', password='Password123!')
        self.profile_a = StudentProfile.objects.create(user=self.user_a, full_name='Student A')
        
        self.role = JobRole.objects.create(name='Python Backend Developer')
        
        # Create skills
        self.skill_python = Skill.objects.create(name='Python', category=Skill.Category.PROGRAMMING_LANGUAGE)
        
        # Set up role requirements
        JobRoleSkill.objects.create(job_role=self.role, skill=self.skill_python, importance=JobRoleSkill.Importance.HIGH, required_level=SkillLevel.ADVANCED)

    def test_readiness_formula_weights(self):
        w_skill = Decimal('0.40')
        w_project = Decimal('0.20')
        w_resume = Decimal('0.15')
        w_exp = Decimal('0.10')
        w_cert = Decimal('0.05')
        w_roadmap = Decimal('0.10')
        
        total_weight = w_skill + w_project + w_resume + w_exp + w_cert + w_roadmap
        self.assertEqual(total_weight, Decimal('1.00'))

    def test_readiness_zero_data(self):
        from analyzer.services.readiness import calculate_career_readiness
        readiness = calculate_career_readiness(self.profile_a, self.role)
        
        self.assertEqual(readiness['skill_match'], Decimal('0.00'))
        self.assertEqual(readiness['project_strength'], Decimal('0.00'))
        self.assertEqual(readiness['resume_completeness'], Decimal('0.00'))
        self.assertEqual(readiness['experience'], Decimal('0.00'))
        self.assertEqual(readiness['certification'], Decimal('0.00'))
        self.assertEqual(readiness['roadmap_progress'], Decimal('0.00'))
        self.assertEqual(readiness['career_readiness'], Decimal('0.00'))

    def test_readiness_perfect_data(self):
        # Setup perfect profile data
        # 1. Skill Match
        StudentSkill.objects.create(student=self.profile_a, skill=self.skill_python, skill_level=SkillLevel.ADVANCED, source=StudentSkill.Source.MANUAL)
        self.profile_a.target_role = self.role
        self.profile_a.save()
        
        # Run Phase 9 Analysis
        from analyzer.services.scoring import analyze_student_against_role
        analysis = analyze_student_against_role(self.profile_a, self.role)
        self.assertEqual(float(analysis.skill_match_score), 100.00)
        
        # 2. Projects
        Project.objects.create(student=self.profile_a, name="P1", description="desc", technologies="t")
        Project.objects.create(student=self.profile_a, name="P2", description="desc", technologies="t")
        
        # 3. Resume
        Resume.objects.create(student=self.profile_a, file=SimpleUploadedFile("r.pdf", b"pdf"), original_filename="r.pdf", processing_status=Resume.ProcessingStatus.PROCESSED)
        
        # 4. Experience
        import datetime
        Experience.objects.create(student=self.profile_a, company="C1", role="R1", start_date=datetime.date(2026, 1, 1), description="desc", skills_used="s")
        Experience.objects.create(student=self.profile_a, company="C2", role="R2", start_date=datetime.date(2026, 2, 1), description="desc", skills_used="s")
        
        # 5. Certifications
        Certification.objects.create(student=self.profile_a, name="Cert1", issuing_organization="Org1", credential_url="http://site.com")
        Certification.objects.create(student=self.profile_a, name="Cert2", issuing_organization="Org2", credential_url="http://site.com")
        
        # Calculate
        from analyzer.services.readiness import calculate_career_readiness
        readiness = calculate_career_readiness(self.profile_a, self.role)
        
        self.assertEqual(readiness['skill_match'], Decimal('100.00'))
        self.assertEqual(readiness['project_strength'], Decimal('100.00'))
        self.assertEqual(readiness['resume_completeness'], Decimal('100.00'))
        self.assertEqual(readiness['experience'], Decimal('100.00'))
        self.assertEqual(readiness['certification'], Decimal('100.00'))
        self.assertEqual(readiness['roadmap_progress'], Decimal('0.00'))
        
        # Total weight contribution: 40 + 20 + 15 + 10 + 5 + 0 = 90%
        self.assertEqual(readiness['career_readiness'], Decimal('90.00'))


class Phase11CareerRoadmapTests(TestCase):
    def setUp(self):
        # Create users
        self.user_a = User.objects.create_user(username='student_a@example.com', email='student_a@example.com', password='Password123!')
        self.profile_a = StudentProfile.objects.create(user=self.user_a, full_name='Student A')
        
        self.user_b = User.objects.create_user(username='student_b@example.com', email='student_b@example.com', password='Password123!')
        self.profile_b = StudentProfile.objects.create(user=self.user_b, full_name='Student B')
        
        self.role = JobRole.objects.create(name='Python Backend Developer')
        
        # Create canonical skills
        self.skill_python = Skill.objects.create(name='Python', category=Skill.Category.PROGRAMMING_LANGUAGE)
        self.skill_sql = Skill.objects.create(name='SQL', category=Skill.Category.DATABASE)
        self.skill_git = Skill.objects.create(name='Git', category=Skill.Category.TOOLS)
        self.skill_rest = Skill.objects.create(name='REST API', category=Skill.Category.BACKEND)
        self.skill_docker = Skill.objects.create(name='Docker', category=Skill.Category.TOOLS)
        self.skill_django = Skill.objects.create(name='Django', category=Skill.Category.BACKEND)
        
        # Set up role requirements
        JobRoleSkill.objects.create(job_role=self.role, skill=self.skill_python, importance=JobRoleSkill.Importance.HIGH, required_level=SkillLevel.ADVANCED)
        JobRoleSkill.objects.create(job_role=self.role, skill=self.skill_sql, importance=JobRoleSkill.Importance.MEDIUM, required_level=SkillLevel.INTERMEDIATE)
        JobRoleSkill.objects.create(job_role=self.role, skill=self.skill_git, importance=JobRoleSkill.Importance.LOW, required_level=SkillLevel.INTERMEDIATE)
        JobRoleSkill.objects.create(job_role=self.role, skill=self.skill_rest, importance=JobRoleSkill.Importance.HIGH, required_level=SkillLevel.INTERMEDIATE)
        JobRoleSkill.objects.create(job_role=self.role, skill=self.skill_docker, importance=JobRoleSkill.Importance.LOW, required_level=SkillLevel.BEGINNER)
        JobRoleSkill.objects.create(job_role=self.role, skill=self.skill_django, importance=JobRoleSkill.Importance.HIGH, required_level=SkillLevel.INTERMEDIATE)

    def test_roadmap_generation_excludes_satisfied_skills(self):
        # Student A satisfies: Python Advanced, SQL Intermediate, Git Intermediate
        StudentSkill.objects.create(student=self.profile_a, skill=self.skill_python, skill_level=SkillLevel.ADVANCED, source=StudentSkill.Source.MANUAL)
        StudentSkill.objects.create(student=self.profile_a, skill=self.skill_sql, skill_level=SkillLevel.INTERMEDIATE, source=StudentSkill.Source.MANUAL)
        StudentSkill.objects.create(student=self.profile_a, skill=self.skill_git, skill_level=SkillLevel.INTERMEDIATE, source=StudentSkill.Source.MANUAL)
        
        self.profile_a.target_role = self.role
        self.profile_a.save()
        
        from analyzer.services.scoring import analyze_student_against_role
        analysis = analyze_student_against_role(self.profile_a, self.role)
        
        from analyzer.services.roadmap import generate_roadmap
        roadmap = generate_roadmap(self.profile_a, self.role, analysis)
        
        # Check generated items
        items = list(roadmap.items.all())
        skills_in_roadmap = {item.skill.name for item in items}
        
        # Excludes satisfied
        self.assertNotIn('Python', skills_in_roadmap)
        self.assertNotIn('SQL', skills_in_roadmap)
        self.assertNotIn('Git', skills_in_roadmap)
        
        # Includes unsatisfied
        self.assertIn('REST API', skills_in_roadmap)
        self.assertIn('Docker', skills_in_roadmap)
        self.assertIn('Django', skills_in_roadmap)

    def test_roadmap_priority_and_dependency_ordering(self):
        # All skills are missing (Python, SQL, Git, REST, Docker, Django)
        # Note: REST API has HIGH priority and depends on Django (which depends on Python)
        self.profile_a.target_role = self.role
        self.profile_a.save()
        
        from analyzer.services.scoring import analyze_student_against_role
        analysis = analyze_student_against_role(self.profile_a, self.role)
        
        from analyzer.services.roadmap import generate_roadmap
        roadmap = generate_roadmap(self.profile_a, self.role, analysis)
        
        items = list(roadmap.items.all())
        
        # Map item orders
        order = {}
        for item in items:
            if item.skill.name not in order:
                order[item.skill.name] = item.order
                
        # Python must come before Django
        self.assertLess(order['Python'], order['Django'])
        
        # Django must come before REST API
        self.assertLess(order['Django'], order['REST API'])

    def test_roadmap_item_progress_boundaries(self):
        # Create a simple roadmap item
        roadmap = Roadmap.objects.create(
            analysis=Analysis.objects.create(student=self.profile_a, target_role=self.role, skill_match_score=0),
            title="Roadmap A",
            duration_weeks=1
        )
        item = RoadmapItem.objects.create(
            roadmap=roadmap,
            title="Item 1",
            week_number=1,
            skill=self.skill_python,
            order=1
        )
        progress = Progress.objects.create(
            roadmap_item=item,
            status=Progress.Status.NOT_STARTED,
            completion_percentage=0
        )
        
        from analyzer.services.roadmap import update_roadmap_item_progress
        
        # 0 -> NOT_STARTED
        update_roadmap_item_progress(item, 0)
        item.refresh_from_db()
        self.assertEqual(item.progress.status, Progress.Status.NOT_STARTED)
        self.assertEqual(item.progress.completion_percentage, 0)
        
        # 50 -> IN_PROGRESS
        update_roadmap_item_progress(item, 50)
        item.refresh_from_db()
        self.assertEqual(item.progress.status, Progress.Status.IN_PROGRESS)
        self.assertEqual(item.progress.completion_percentage, 50)
        
        # 100 -> COMPLETED
        update_roadmap_item_progress(item, 100)
        item.refresh_from_db()
        self.assertEqual(item.progress.status, Progress.Status.COMPLETED)
        self.assertEqual(item.progress.completion_percentage, 100)
        
        # Invalid values rejected
        with self.assertRaises(ValueError):
            update_roadmap_item_progress(item, -1)
        with self.assertRaises(ValueError):
            update_roadmap_item_progress(item, 101)

    def test_roadmap_overall_progress(self):
        # Create analysis
        analysis = Analysis.objects.create(student=self.profile_a, target_role=self.role, skill_match_score=0)
        roadmap = Roadmap.objects.create(analysis=analysis, title="Roadmap", duration_weeks=2)
        
        # Create 4 items
        item1 = RoadmapItem.objects.create(roadmap=roadmap, title="I1", week_number=1, skill=self.skill_python, order=1)
        progress1 = Progress.objects.create(roadmap_item=item1, status=Progress.Status.NOT_STARTED, completion_percentage=0)
        
        item2 = RoadmapItem.objects.create(roadmap=roadmap, title="I2", week_number=2, skill=self.skill_django, order=2)
        progress2 = Progress.objects.create(roadmap_item=item2, status=Progress.Status.NOT_STARTED, completion_percentage=0)
        
        item3 = RoadmapItem.objects.create(roadmap=roadmap, title="I3", week_number=3, skill=self.skill_rest, order=3)
        progress3 = Progress.objects.create(roadmap_item=item3, status=Progress.Status.NOT_STARTED, completion_percentage=0)
        
        item4 = RoadmapItem.objects.create(roadmap=roadmap, title="I4", week_number=4, skill=self.skill_docker, order=4)
        progress4 = Progress.objects.create(roadmap_item=item4, status=Progress.Status.NOT_STARTED, completion_percentage=0)
        
        from analyzer.services.roadmap import calculate_roadmap_progress
        
        # Initially 0%
        self.assertEqual(calculate_roadmap_progress(roadmap), Decimal('0.00'))
        
        # Complete 2 items
        progress1.status = Progress.Status.COMPLETED
        progress1.completion_percentage = 100
        progress1.save()
        
        progress2.status = Progress.Status.COMPLETED
        progress2.completion_percentage = 100
        progress2.save()
        
        # Expect 50%
        self.assertEqual(calculate_roadmap_progress(roadmap), Decimal('50.00'))
        analysis.refresh_from_db()
        self.assertEqual(analysis.roadmap_progress, Decimal('50.00'))

    def test_roadmap_regeneration_clears_old_items(self):
        # 1. REST API is missing
        self.profile_a.target_role = self.role
        self.profile_a.save()
        
        from analyzer.services.scoring import analyze_student_against_role
        analysis = analyze_student_against_role(self.profile_a, self.role)
        
        from analyzer.services.roadmap import generate_roadmap
        roadmap = generate_roadmap(self.profile_a, self.role, analysis)
        self.assertTrue(roadmap.items.filter(skill=self.skill_rest).exists())
        
        # 2. Add/confirm REST API
        StudentSkill.objects.create(student=self.profile_a, skill=self.skill_rest, skill_level=SkillLevel.INTERMEDIATE, source=StudentSkill.Source.MANUAL)
        
        # Re-run analysis & generate
        analysis = analyze_student_against_role(self.profile_a, self.role)
        roadmap = generate_roadmap(self.profile_a, self.role, analysis)
        
        # REST API is now excluded
        self.assertFalse(roadmap.items.filter(skill=self.skill_rest).exists())

    def test_roadmap_user_isolation(self):
        self.profile_a.target_role = self.role
        self.profile_a.save()
        
        # Run analysis & generate for Student A
        from analyzer.services.scoring import analyze_student_against_role
        analysis_a = analyze_student_against_role(self.profile_a, self.role)
        from analyzer.services.roadmap import generate_roadmap
        roadmap_a = generate_roadmap(self.profile_a, self.role, analysis_a)
        
        # Anonymous User redirects
        response = self.client.get(reverse('analyzer:career_roadmap'))
        self.assertEqual(response.status_code, 302)
        
        # Student B cannot access Student A's roadmap view directly
        self.client.force_login(self.user_b)
        response = self.client.get(reverse('analyzer:career_roadmap'))
        self.assertRedirects(response, reverse('analyzer:skill_analysis'))
        
        # Try updating Student A's item progress with Student B session
        item_a = roadmap_a.items.first()
        response = self.client.post(reverse('analyzer:update_roadmap_item', kwargs={'pk': item_a.id}), {'progress': 50})
        # Returns 404 since it filters by student=profile
        self.assertEqual(response.status_code, 404)

    def test_roadmap_determinism(self):
        self.profile_a.target_role = self.role
        self.profile_a.save()
        
        from analyzer.services.scoring import analyze_student_against_role
        analysis = analyze_student_against_role(self.profile_a, self.role)
        
        from analyzer.services.roadmap import generate_roadmap
        roadmap_1 = generate_roadmap(self.profile_a, self.role, analysis)
        items_1 = [item.skill.name for item in roadmap_1.items.all()]
        
        # Re-generate and check order matches exactly
        roadmap_2 = generate_roadmap(self.profile_a, self.role, analysis)
        items_2 = [item.skill.name for item in roadmap_2.items.all()]
        
        self.assertEqual(items_1, items_2)



