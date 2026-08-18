PROFILE_COMPLETENESS_FIELDS = (
    'full_name',
    'college',
    'degree',
    'branch',
    'current_semester',
    'graduation_year',
    'cgpa',
    'location',
    'career_goal',
)


def calculate_profile_completeness(profile):
    """Return completed profile fields as a deterministic percentage."""
    completed_fields = sum(
        bool(getattr(profile, field_name) is not None and getattr(profile, field_name) != '')
        for field_name in PROFILE_COMPLETENESS_FIELDS
    )
    return round((completed_fields / len(PROFILE_COMPLETENESS_FIELDS)) * 100)
