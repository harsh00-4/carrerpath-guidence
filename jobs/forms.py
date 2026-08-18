from django import forms

from profiles.models import StudentSkill


class StudentSkillForm(forms.ModelForm):
    class Meta:
        model = StudentSkill
        fields = ('skill', 'skill_level')

    def __init__(self, *args, student=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.student = student
        self.fields['skill'].queryset = self.fields['skill'].queryset.order_by('name')

    def clean_skill(self):
        skill = self.cleaned_data['skill']
        if self.student and StudentSkill.objects.filter(student=self.student, skill=skill).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(f'You already have {skill.name} in your skill profile. You can edit its level.')
        return skill
