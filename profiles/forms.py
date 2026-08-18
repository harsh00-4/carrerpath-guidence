from django import forms

from .models import StudentProfile, Resume


class StudentProfileForm(forms.ModelForm):
    class Meta:
        model = StudentProfile
        fields = (
            'full_name', 'college', 'degree', 'branch', 'current_semester',
            'graduation_year', 'cgpa', 'location', 'career_goal',
        )
        labels = {
            'cgpa': 'CGPA',
            'current_semester': 'Current semester',
            'graduation_year': 'Graduation year',
            'career_goal': 'Career goal',
        }

    def clean_full_name(self):
        full_name = self.cleaned_data['full_name'].strip()
        if not full_name:
            raise forms.ValidationError('Enter your full name.')
        return full_name


class ResumeUploadForm(forms.ModelForm):
    class Meta:
        model = Resume
        fields = ('file',)

    def clean_file(self):
        import os
        from django.conf import settings
        file = self.cleaned_data.get('file')
        if not file:
            raise forms.ValidationError('No file was uploaded.')

        # 1. Reject empty files
        if file.size == 0:
            raise forms.ValidationError('The uploaded file is empty.')

        # 2. Size validation
        max_size_mb = getattr(settings, 'MAX_RESUME_SIZE_MB', 5)
        if file.size > max_size_mb * 1024 * 1024:
            raise forms.ValidationError(f'Your resume file is too large. Please upload a file smaller than {max_size_mb} MB.')

        # 3. Extension validation
        ext = os.path.splitext(file.name)[1].lower()
        if ext not in ('.pdf', '.docx'):
            raise forms.ValidationError('Unsupported file format. Only PDF and DOCX files are allowed.')

        # 4. MIME/content type validation where practical
        allowed_mime_types = (
            'application/pdf',
            'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            'application/msword',
            'application/octet-stream',
        )
        if file.content_type and file.content_type not in allowed_mime_types:
            raise forms.ValidationError('Invalid file type. Please upload a valid PDF or DOCX document.')

        return file

