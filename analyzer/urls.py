from django.urls import path
from . import views

app_name = 'analyzer'

urlpatterns = [
    path('analysis/', views.skill_analysis, name='skill_analysis'),
    path('analysis/run/', views.run_skill_analysis, name='run_skill_analysis'),
    path('analysis/select-role/', views.select_target_role, name='select_target_role'),
    path('roadmap/', views.career_roadmap, name='career_roadmap'),
    path('roadmap/generate/', views.generate_career_roadmap, name='generate_career_roadmap'),
    path('roadmap/item/<int:pk>/update/', views.update_roadmap_item, name='update_roadmap_item'),
    path('project-recommendations/', views.project_recommendations, name='project_recommendations'),
    path('project-recommendations/<slug:slug>/', views.project_detail, name='project_detail'),
]
