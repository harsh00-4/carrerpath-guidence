from django.urls import path

from . import views


app_name = 'profiles'

urlpatterns = [
    path('', views.profile_detail, name='detail'),
    path('edit/', views.profile_edit, name='edit'),
    path('resume/', views.resume_detail, name='resume_detail'),
    path('resume/upload/', views.resume_upload, name='resume_upload'),
    path('resume/delete/<int:pk>/', views.resume_delete, name='resume_delete'),
    path('resume/analyze/', views.resume_analyze, name='resume_analyze'),
    path('resume/detection/<int:pk>/confirm/', views.resume_detection_confirm, name='resume_detection_confirm'),
    path('resume/detection/<int:pk>/reject/', views.resume_detection_reject, name='resume_detection_reject'),
]
