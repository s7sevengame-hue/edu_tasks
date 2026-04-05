"""URL configuration for the tasks application."""
from django.urls import path

from . import views

app_name = 'tasks'

urlpatterns = [
    # Home
    path('', views.home, name='home'),

    # Task CRUD
    path('tasks/', views.TaskListView.as_view(), name='task_list'),
    path('tasks/add/', views.TaskCreateView.as_view(), name='task_add'),
    path(
        'tasks/<int:pk>/',
        views.TaskDetailView.as_view(),
        name='task_detail',
    ),
    path(
        'tasks/<int:pk>/edit/',
        views.TaskUpdateView.as_view(),
        name='task_edit',
    ),
    path(
        'tasks/<int:pk>/delete/',
        views.TaskDeleteView.as_view(),
        name='task_delete',
    ),

    # Solve mode
    path('solve/', views.solve_mode, name='solve_mode'),
    path('solve/next/', views.next_task, name='next_task'),

    # Profile
    path('profile/', views.profile, name='profile'),
    path(
        'profile/reset-progress/',
        views.reset_progress,
        name='reset_progress',
    ),

    # Registration (custom)
    path('accounts/register/', views.register, name='register'),
]
