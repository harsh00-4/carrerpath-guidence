from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import StudentProfile
from .services import calculate_profile_completeness


User = get_user_model()


class ProfileTests(TestCase):
    def create_profile(self, email, full_name):
        user = User.objects.create_user(username=email, email=email, password='StrongPass123!')
        return StudentProfile.objects.create(user=user, full_name=full_name)

    def profile_data(self, **overrides):
        data = {
            'full_name': 'Asha Sharma',
            'college': 'Example Institute of Technology',
            'degree': 'B.Tech',
            'branch': 'Computer Science',
            'current_semester': 6,
            'graduation_year': 2027,
            'cgpa': '8.40',
            'location': 'Pune',
            'career_goal': 'Python Backend Developer',
        }
        data.update(overrides)
        return data

    def test_authenticated_user_can_view_own_profile(self):
        profile = self.create_profile('asha@example.com', 'Asha Sharma')
        self.client.force_login(profile.user)

        response = self.client.get(reverse('profiles:detail'))

        self.assertContains(response, 'Asha Sharma')
        self.assertContains(response, '11%')

    def test_authenticated_user_can_edit_own_profile(self):
        profile = self.create_profile('asha@example.com', 'Asha Sharma')
        self.client.force_login(profile.user)

        response = self.client.post(reverse('profiles:edit'), self.profile_data())

        self.assertRedirects(response, reverse('profiles:detail'))
        profile.refresh_from_db()
        self.assertEqual(profile.cgpa, Decimal('8.40'))
        self.assertEqual(profile.career_goal, 'Python Backend Developer')

    def test_anonymous_user_is_redirected_to_login(self):
        for url_name in ('profiles:detail', 'profiles:edit'):
            response = self.client.get(reverse(url_name))
            self.assertRedirects(response, f"{reverse('accounts:login')}?next={reverse(url_name)}")

    def test_user_cannot_modify_another_users_profile(self):
        first_profile = self.create_profile('first@example.com', 'First Student')
        second_profile = self.create_profile('second@example.com', 'Second Student')
        self.client.force_login(second_profile.user)

        self.client.post(reverse('profiles:edit'), self.profile_data(full_name='Second Updated'))

        first_profile.refresh_from_db()
        second_profile.refresh_from_db()
        self.assertEqual(first_profile.full_name, 'First Student')
        self.assertEqual(second_profile.full_name, 'Second Updated')

    def test_invalid_academic_values_are_rejected(self):
        profile = self.create_profile('asha@example.com', 'Asha Sharma')
        self.client.force_login(profile.user)

        response = self.client.post(
            reverse('profiles:edit'),
            self.profile_data(cgpa='10.5', current_semester=0, graduation_year=1800),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Ensure this value is less than or equal to 10.')
        self.assertContains(response, 'Ensure this value is greater than or equal to 1.')

    def test_completeness_uses_filled_profile_fields(self):
        profile = self.create_profile('asha@example.com', 'Asha Sharma')
        self.assertEqual(calculate_profile_completeness(profile), 11)


from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from .models import Resume

class ResumeUploadTests(TestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(username='student1@example.com', email='student1@example.com', password='Password123!')
        self.profile1 = StudentProfile.objects.create(user=self.user1, full_name='Student One')

        self.user2 = User.objects.create_user(username='student2@example.com', email='student2@example.com', password='Password123!')
        self.profile2 = StudentProfile.objects.create(user=self.user2, full_name='Student Two')

    def test_valid_pdf_upload(self):
        self.client.force_login(self.user1)
        pdf_file = SimpleUploadedFile("resume.pdf", b"%PDF-1.4 content here", content_type="application/pdf")
        response = self.client.post(reverse('profiles:resume_upload'), {'file': pdf_file})
        self.assertRedirects(response, reverse('profiles:resume_detail'))
        
        # Check database record
        resume = Resume.objects.get(student=self.profile1)
        self.assertEqual(resume.original_filename, 'resume.pdf')
        self.assertEqual(resume.processing_status, Resume.ProcessingStatus.PENDING)
        self.assertEqual(resume.extracted_text, '')

    def test_valid_docx_upload(self):
        self.client.force_login(self.user1)
        docx_file = SimpleUploadedFile("resume.docx", b"PK docx content here", content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        response = self.client.post(reverse('profiles:resume_upload'), {'file': docx_file})
        self.assertRedirects(response, reverse('profiles:resume_detail'))
        self.assertTrue(Resume.objects.filter(student=self.profile1, original_filename='resume.docx').exists())

    def test_invalid_extension_rejected(self):
        self.client.force_login(self.user1)
        exe_file = SimpleUploadedFile("danger.exe", b"MZ content", content_type="application/octet-stream")
        response = self.client.post(reverse('profiles:resume_upload'), {'file': exe_file})
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context['form'], 'file', 'Unsupported file format. Only PDF and DOCX files are allowed.')

    def test_empty_file_rejected(self):
        self.client.force_login(self.user1)
        empty_file = SimpleUploadedFile("empty.pdf", b"", content_type="application/pdf")
        response = self.client.post(reverse('profiles:resume_upload'), {'file': empty_file})
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context['form'], 'file', 'The submitted file is empty.')

    @override_settings(MAX_RESUME_SIZE_MB=1)
    def test_oversized_file_rejected(self):
        self.client.force_login(self.user1)
        oversized = SimpleUploadedFile("huge.pdf", b"a" * (1100 * 1024), content_type="application/pdf")
        response = self.client.post(reverse('profiles:resume_upload'), {'file': oversized})
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context['form'], 'file', 'Your resume file is too large. Please upload a file smaller than 1 MB.')

    def test_anonymous_user_cannot_upload(self):
        response = self.client.get(reverse('profiles:resume_upload'))
        self.assertRedirects(response, f"{reverse('accounts:login')}?next={reverse('profiles:resume_upload')}")

    def test_student_isolation(self):
        resume1 = Resume.objects.create(
            student=self.profile1,
            file=SimpleUploadedFile("r1.pdf", b"%PDF...", content_type="application/pdf"),
            original_filename="r1.pdf",
            processing_status=Resume.ProcessingStatus.PENDING
        )
        
        self.client.force_login(self.user2)
        response = self.client.get(reverse('profiles:resume_delete', args=[resume1.pk]))
        self.assertEqual(response.status_code, 404)
        
        response = self.client.post(reverse('profiles:resume_delete', args=[resume1.pk]))
        self.assertEqual(response.status_code, 404)

    def test_delete_own_resume(self):
        self.client.force_login(self.user1)
        resume = Resume.objects.create(
            student=self.profile1,
            file=SimpleUploadedFile("r1.pdf", b"%PDF...", content_type="application/pdf"),
            original_filename="r1.pdf",
            processing_status=Resume.ProcessingStatus.PENDING
        )
        self.assertEqual(Resume.objects.count(), 1)
        response = self.client.post(reverse('profiles:resume_delete', args=[resume.pk]))
        self.assertRedirects(response, reverse('profiles:resume_detail'))
        self.assertEqual(Resume.objects.count(), 0)

    def test_replacement_resets_status(self):
        self.client.force_login(self.user1)
        resume1 = Resume.objects.create(
            student=self.profile1,
            file=SimpleUploadedFile("r1.pdf", b"%PDF...", content_type="application/pdf"),
            original_filename="r1.pdf",
            processing_status=Resume.ProcessingStatus.PROCESSED
        )
        
        pdf_file = SimpleUploadedFile("r2.pdf", b"%PDF-1.4 second", content_type="application/pdf")
        response = self.client.post(reverse('profiles:resume_upload'), {'file': pdf_file})
        self.assertRedirects(response, reverse('profiles:resume_detail'))
        
        self.assertEqual(Resume.objects.filter(student=self.profile1).count(), 1)
        new_resume = Resume.objects.get(student=self.profile1)
        self.assertEqual(new_resume.original_filename, 'r2.pdf')
        self.assertEqual(new_resume.processing_status, Resume.ProcessingStatus.PENDING)

