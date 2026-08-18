from django.core.management.base import BaseCommand
from jobs.models import JobRole, JobRoleSkill, Skill


SKILLS = {
    'programming_language': ['Python', 'Java', 'C', 'C++', 'JavaScript', 'HTML', 'CSS'],
    'backend': ['Django', 'Flask', 'FastAPI', 'REST API', 'Testing'],
    'database': ['SQL', 'MySQL', 'PostgreSQL', 'SQLite', 'MongoDB'],
    'data': ['Pandas', 'NumPy', 'Matplotlib', 'Excel', 'Power BI', 'Data Visualization'],
    'ai_ml': ['Machine Learning', 'Scikit-learn', 'TensorFlow', 'PyTorch', 'NLP', 'Statistics'],
    'devops': ['Git', 'GitHub', 'Docker', 'Linux', 'AWS', 'CI/CD', 'Networking'],
    'other': ['Programming Fundamentals', 'Data Structures', 'Algorithms', 'Cybersecurity Fundamentals'],
}
ROLES = {
    'Python Backend Developer': [('Python','high',3),('SQL','high',2),('REST API','high',2),('Django','high',2),('Git','medium',2),('PostgreSQL','medium',2),('Docker','medium',1),('Testing','medium',1),('Linux','low',1)],
    'Data Analyst': [('Python','high',2),('SQL','high',2),('Excel','high',2),('Pandas','high',2),('NumPy','medium',2),('Matplotlib','medium',1),('Statistics','high',2),('Power BI','medium',2)],
    'Data Scientist': [('Python','high',3),('SQL','medium',2),('Pandas','high',3),('NumPy','high',2),('Statistics','high',3),('Machine Learning','high',2),('Scikit-learn','high',2),('Data Visualization','medium',2)],
    'Machine Learning Engineer': [('Python','high',3),('Machine Learning','high',3),('Scikit-learn','high',2),('Statistics','high',2),('NumPy','medium',2),('Pandas','medium',2),('Git','medium',2),('Docker','medium',1),('Linux','low',1)],
    'Full Stack Developer': [('Python','high',2),('Django','high',2),('REST API','high',2),('HTML','high',2),('CSS','high',2),('JavaScript','high',2),('SQL','medium',2),('Git','medium',2)],
    'Software Developer': [('Python','high',2),('Programming Fundamentals','high',2),('Data Structures','high',2),('Algorithms','high',2),('SQL','medium',2),('Git','medium',2),('Testing','medium',1)],
    'Cybersecurity Analyst': [('Python','medium',2),('Linux','high',2),('Networking','high',2),('Cybersecurity Fundamentals','high',2),('Git','low',1),('SQL','medium',2)],
    'Cloud/DevOps Engineer': [('Linux','high',2),('Git','high',2),('Docker','high',2),('CI/CD','high',2),('AWS','high',2),('Python','medium',2),('Networking','medium',2)],
}

class Command(BaseCommand):
    help = 'Create or update curated skills, job roles, and role requirements.'
    def handle(self, *args, **options):
        ALIASES = {
            'PostgreSQL': 'Postgres, postgresql, postgres',
            'Django REST Framework': 'DRF, Django REST Framework, django rest framework',
            'Scikit-learn': 'Scikit Learn, Scikit-learn, sklearn',
            'Machine Learning': 'ML, Machine Learning, machine learning',
            'NLP': 'Natural Language Processing, NLP, nlp',
            'Python': 'Python, Python 3, python',
            'JavaScript': 'JS, JavaScript, javascript',
            'TypeScript': 'TS, TypeScript, typescript',
            'REST API': 'REST API, RESTful API, rest api, RESTful APIs',
            'Git': 'Git, git, Git VCS',
            'Docker': 'Docker, docker, containerization'
        }
        skills = {}
        for category, names in SKILLS.items():
            for name in names:
                aliases_str = ALIASES.get(name, '')
                skills[name], created = Skill.objects.get_or_create(
                    name=name,
                    defaults={'category': category, 'aliases': aliases_str}
                )
                if not created:
                    skills[name].aliases = aliases_str
                    skills[name].save()
        for role_name, requirements in ROLES.items():
            role, _ = JobRole.objects.get_or_create(name=role_name)
            for skill_name, importance, level in requirements:
                JobRoleSkill.objects.update_or_create(job_role=role, skill=skills[skill_name], defaults={'importance': importance, 'required_level': level})
        self.stdout.write(self.style.SUCCESS(f'{Skill.objects.count()} skills, {JobRole.objects.count()} roles, {JobRoleSkill.objects.count()} role requirements available.'))

