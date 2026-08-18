from decimal import Decimal
from profiles.models import StudentSkill, SkillLevel
from jobs.models import JobRoleSkill, Skill
from analyzer.models import Analysis, SkillGap, Roadmap, RoadmapItem, Progress

SKILL_METADATA = {
    'Python': {
        'objective': 'Understand variables, control flow, loops, data types, and core programming concepts.',
        'task': 'Write scripts utilizing lists, dictionaries, functions, and standard libraries in Python.',
        'outcome': 'Able to write basic scripts, utilize built-in data types, and execute Python code locally.'
    },
    'Django': {
        'objective': 'Learn Django MTV architecture, models, ORM queries, views, and routing.',
        'task': 'Build a simple web application containing database models and templates.',
        'outcome': 'Can run local servers, configure settings, define models, and display data in templates.'
    },
    'REST API': {
        'objective': 'Understand HTTP methods, endpoints, request/response structure, and REST principles.',
        'task': 'Create a set of CRUD endpoints using Django REST patterns.',
        'outcome': 'Able to create and test basic REST endpoints using local test tools.'
    },
    'PostgreSQL': {
        'objective': 'Learn relational database schemas, SQL queries, table joins, and Django integration.',
        'task': 'Configure PostgreSQL settings, define model relationships, and run migrations.',
        'outcome': 'Can run model database queries and verify relations are stored in relational tables.'
    },
    'Docker': {
        'objective': 'Understand containers, images, Dockerfiles, and container running.',
        'task': 'Write a Dockerfile to package the Django application and run it.',
        'outcome': 'Able to package applications inside Docker containers and run them locally.'
    },
    'Git': {
        'objective': 'Learn version control, repositories, commits, branches, and remote pushing.',
        'task': 'Initialize a repository, make commits, and merge branches.',
        'outcome': 'Use Git command line or UI to track code edits and review history.'
    },
    'SQL': {
        'objective': 'Understand database tables, SQL SELECT queries, filters, and joins.',
        'task': 'Write queries to select, insert, update, and delete data from a relational database.',
        'outcome': 'Write clean SQL statements to filter and retrieve relational database data.'
    },
}

DEPENDENCIES = {
    'Django': ['Python'],
    'Flask': ['Python'],
    'FastAPI': ['Python'],
    'REST API': ['Python', 'Django'],
    'Pandas': ['Python'],
    'NumPy': ['Python'],
    'Machine Learning': ['Python', 'Statistics'],
    'Scikit-learn': ['Python', 'Machine Learning'],
    'PostgreSQL': ['SQL'],
    'MySQL': ['SQL'],
    'SQLite': ['SQL'],
}

def sequence_gaps(gaps, dependencies):
    """
    Sort gaps respecting dependencies.
    If A is a prerequisite for B, and both A and B are in the gaps list, A must appear before B.
    """
    gap_skill_names = {g.skill.name for g in gaps}
    
    # Adjacency list and in-degree counts
    adj = {name: [] for name in gap_skill_names}
    in_degree = {name: 0 for name in gap_skill_names}
    
    for name in gap_skill_names:
        prereqs = dependencies.get(name, [])
        for prereq in prereqs:
            if prereq in gap_skill_names:
                adj[prereq].append(name)
                in_degree[name] += 1
                
    priority_order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}
    gaps_by_name = {g.skill.name: g for g in gaps}
    
    # Ready set (0 prerequisites in gaps)
    ready = [name for name in gap_skill_names if in_degree[name] == 0]
    result_names = []
    
    while ready:
        # Sort ready queue by priority (Critical first), gap size (larger first), then name
        ready.sort(key=lambda name: (
            priority_order.get(gaps_by_name[name].priority, 4),
            -gaps_by_name[name].gap_size,
            name
        ))
        
        curr = ready.pop(0)
        result_names.append(curr)
        
        for neighbor in adj[curr]:
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                ready.append(neighbor)
                
    leftovers = gap_skill_names - set(result_names)
    if leftovers:
        result_names.extend(sorted(list(leftovers)))
        
    return [gaps_by_name[name] for name in result_names]


def generate_roadmap(student_profile, job_role, analysis) -> Roadmap:
    """
    Personalized Roadmap generation algorithm:
    1. Selects active gaps (MISSING or NEEDS_IMPROVEMENT)
    2. Excludes already-satisfied skills
    3. Sequences them by dependencies and priorities
    4. Generates week-by-week units with tasks and outcomes
    """
    # 1. Fetch active gaps for this analysis
    gaps = SkillGap.objects.filter(analysis=analysis).exclude(status=SkillGap.Status.STRONG)
    
    # Clear previous roadmap if exists to prevent duplicates
    if hasattr(analysis, 'roadmap'):
        analysis.roadmap.delete()
        
    if not gaps.exists():
        # No gaps -> create an empty roadmap shell
        roadmap = Roadmap.objects.create(
            analysis=analysis,
            title=f"Career Roadmap - {job_role.name}",
            description="All skill requirements are currently satisfied.",
            duration_weeks=0
        )
        return roadmap
        
    # 2. Sequence gaps by priority and dependencies
    ordered_gaps = sequence_gaps(list(gaps), DEPENDENCIES)
    
    roadmap = Roadmap.objects.create(
        analysis=analysis,
        title=f"Career Roadmap - {job_role.name}",
        description=f"Personalized path to readiness for the {job_role.name} role.",
        duration_weeks=0
    )
    
    current_week = 1
    for gap in ordered_gaps:
        # Determine duration: Critical gets 2 weeks, others get 1 week
        duration = 2 if gap.priority == SkillGap.Priority.CRITICAL else 1
        
        meta = SKILL_METADATA.get(gap.skill.name, {
            'objective': f"Understand core principles and applications of {gap.skill.name}.",
            'task': f"Build a practical exercise utilizing {gap.skill.name}.",
            'outcome': f"Can demonstrate basic competence in {gap.skill.name}."
        })
        
        if duration == 2:
            # Week 1: Fundamentals
            item1 = RoadmapItem.objects.create(
                roadmap=roadmap,
                title=f"{gap.skill.name} Fundamentals",
                description=f"Introductory concepts, setup, and core syntax/usage of {gap.skill.name}.",
                week_number=current_week,
                skill=gap.skill,
                order=current_week
            )
            Progress.objects.create(
                roadmap_item=item1,
                status=Progress.Status.NOT_STARTED,
                completion_percentage=0
            )
            
            # Week 2: Advanced Integration
            item2 = RoadmapItem.objects.create(
                roadmap=roadmap,
                title=f"{gap.skill.name} Advanced & Integration",
                description=f"Deep dive, optimization, and practical application of {gap.skill.name}.",
                week_number=current_week + 1,
                skill=gap.skill,
                order=current_week + 1
            )
            Progress.objects.create(
                roadmap_item=item2,
                status=Progress.Status.NOT_STARTED,
                completion_percentage=0
            )
            
            current_week += 2
        else:
            # 1 Week: Core Focus
            item = RoadmapItem.objects.create(
                roadmap=roadmap,
                title=f"{gap.skill.name} Core Application",
                description=f"Focus on learning and applying {gap.skill.name} requirements.",
                week_number=current_week,
                skill=gap.skill,
                order=current_week
            )
            Progress.objects.create(
                roadmap_item=item,
                status=Progress.Status.NOT_STARTED,
                completion_percentage=0
            )
            
            current_week += 1
            
    # Update roadmap overall duration
    roadmap.duration_weeks = current_week - 1
    roadmap.save()
    
    # Recalculate progress
    calculate_roadmap_progress(roadmap)
    
    return roadmap


def calculate_roadmap_progress(roadmap) -> Decimal:
    """
    Calculate and save overall roadmap progress to associated Analysis record.
    Formula: completed items / total items * 100
    """
    analysis = roadmap.analysis
    items = roadmap.items.all()
    if not items.exists():
        analysis.roadmap_progress = Decimal('0.00')
        analysis.save()
        return Decimal('0.00')
        
    completed = items.filter(progress__status=Progress.Status.COMPLETED).count()
    progress_val = (Decimal(completed) / Decimal(items.count()) * Decimal('100.00')).quantize(Decimal('0.01'))
    
    analysis.roadmap_progress = progress_val
    analysis.save()
    
    # Also update career readiness score because roadmap progress changed
    from .readiness import calculate_career_readiness
    calculate_career_readiness(analysis.student, analysis.target_role)
    
    return progress_val


def update_roadmap_item_progress(item, percentage: int):
    """
    Updates completion percentage and status for a RoadmapItem.
    Triggers overall roadmap progress calculation.
    """
    if percentage < 0 or percentage > 100:
        raise ValueError("Progress must be between 0 and 100.")
        
    progress_record = item.progress
    progress_record.completion_percentage = percentage
    
    if percentage == 0:
        progress_record.status = Progress.Status.NOT_STARTED
    elif percentage == 100:
        progress_record.status = Progress.Status.COMPLETED
    else:
        progress_record.status = Progress.Status.IN_PROGRESS
        
    progress_record.save()
    
    # Recalculate roadmap overall progress
    calculate_roadmap_progress(item.roadmap)
