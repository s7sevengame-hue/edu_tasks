"""Admin configuration for the tasks application."""
from django.contrib import admin

from .models import Task, UserProgress


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    """Admin interface for Task model."""

    list_display = [
        'topic',
        'subject',
        'difficulty',
        'created_at',
    ]
    list_filter = ['subject', 'difficulty', 'created_at']
    search_fields = ['topic', 'question']
    ordering = ['-created_at']


@admin.register(UserProgress)
class UserProgressAdmin(admin.ModelAdmin):
    """Admin interface for UserProgress model."""

    list_display = [
        'user',
        'task',
        'times_attempted',
        'correct_answers',
        'mastered',
        'last_attempt',
    ]
    list_filter = ['mastered', 'last_attempt']
    search_fields = ['user__username', 'task__topic']
    ordering = ['-last_attempt']
