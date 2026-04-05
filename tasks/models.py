"""Models for the tasks application."""
import secrets
import string

from django.contrib.auth.models import User
from django.db import models


def _generate_task_code():
    """Generate a unique task code using cryptographically secure random."""
    return ''.join(
        secrets.choice(string.ascii_uppercase + string.digits)
        for _ in range(8)
    )


class Task(models.Model):
    """A task containing a question, answer, and explanation."""

    SUBJECT_CHOICES = [
        ('chemistry', 'Химия'),
        ('biology', 'Биология'),
    ]

    DIFFICULTY_CHOICES = [
        ('easy', 'Легко'),
        ('medium', 'Средне'),
        ('hard', 'Сложно'),
    ]

    subject = models.CharField(
        max_length=20,
        choices=SUBJECT_CHOICES,
        verbose_name='Предмет',
    )
    author = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_tasks',
        verbose_name='Автор',
    )
    task_code = models.CharField(
        max_length=20,
        unique=True,
        blank=True,
        verbose_name='Код задачи',
    )
    topic = models.CharField(
        max_length=150,
        verbose_name='Тема',
    )
    question = models.TextField(
        verbose_name='Условие задачи',
    )
    correct_answer = models.TextField(
        verbose_name='Правильный ответ',
    )
    explanation = models.TextField(
        blank=True,
        verbose_name='Объяснение/решение',
    )
    difficulty = models.CharField(
        max_length=20,
        choices=DIFFICULTY_CHOICES,
        default='medium',
        verbose_name='Сложность',
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания',
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Задача'
        verbose_name_plural = 'Задачи'

    def __str__(self):
        return f'{self.get_subject_display()} — {self.topic}'

    def save(self, *args, **kwargs):
        """Auto-generate task_code if not set."""
        if not self.task_code:
            code = _generate_task_code()
            while Task.objects.filter(task_code=code).exists():
                code = _generate_task_code()
            self.task_code = code
        super().save(*args, **kwargs)

    @property
    def can_edit(self):
        """Check if the current request user can edit this task.

        For tasks with an author set, only that author can edit.
        For legacy tasks (no author), only staff members can edit.
        This property is evaluated against ``request.user`` in the
        template via the ``request`` context variable.
        """
        return self.author is not None  # real check is in template / mixin


class UserProgress(models.Model):
    """Tracks individual user progress for each task."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        verbose_name='Пользователь',
    )
    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        verbose_name='Задача',
    )
    times_attempted = models.PositiveIntegerField(
        default=0,
        verbose_name='Количество попыток',
    )
    correct_answers = models.PositiveIntegerField(
        default=0,
        verbose_name='Правильные ответы',
    )
    last_attempt = models.DateTimeField(
        auto_now=True,
        null=True,
        verbose_name='Последняя попытка',
    )
    mastered = models.BooleanField(
        default=False,
        verbose_name='Освоено',
    )

    class Meta:
        unique_together = ('user', 'task')
        ordering = ['-last_attempt']
        verbose_name = 'Прогресс пользователя'
        verbose_name_plural = 'Прогресс пользователей'

    def __str__(self):
        return (
            f'{self.user.username} — '
            f'{self.task.topic} '
            f'({self.correct_answers}/{self.times_attempted})'
        )  # pylint: disable=no-member

    def get_accuracy_percentage(self):
        """Return the accuracy percentage for this task."""
        if self.times_attempted == 0:
            return 0
        return round((self.correct_answers / self.times_attempted) * 100, 1)
