from django.urls import path
from . import views

app_name = 'jobs'
urlpatterns = [
    path('skills/', views.skill_list, name='skill_list'),
    path('skills/add/', views.skill_add, name='skill_add'),
    path('skills/<int:pk>/edit/', views.skill_edit, name='skill_edit'),
    path('skills/<int:pk>/delete/', views.skill_delete, name='skill_delete'),
    path('roles/', views.role_list, name='role_list'),
]
