"""Views for the tasks application."""
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import User
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

from .forms import AnswerForm, CustomUserCreationForm, TaskForm
from .models import Task, UserProgress


# ── Home page ──────────────────────────────────────────────────────────

def home(request):
    """Display the home page with general statistics."""
    total_tasks = Task.objects.count()
    total_users = User.objects.count()
    chemistry_count = Task.objects.filter(subject='chemistry').count()
    biology_count = Task.objects.filter(subject='biology').count()

    context = {
        'total_tasks': total_tasks,
        'total_users': total_users,
        'chemistry_count': chemistry_count,
        'biology_count': biology_count,
    }
    return render(request, 'tasks/home.html', context)


# ── Task CRUD views ────────────────────────────────────────────────────

class TaskListView(ListView):
    """Display a paginated list of all tasks with search and filters."""

    model = Task
    template_name = 'tasks/task_list.html'
    context_object_name = 'tasks'
    paginate_by = 10

    def get_queryset(self):
        """Filter and sort tasks based on GET parameters."""
        queryset = Task.objects.all()

        # Search by topic or question
        search_query = self.request.GET.get('search', '')
        if search_query:
            queryset = queryset.filter(
                Q(topic__icontains=search_query)
                | Q(question__icontains=search_query)
            )

        # Filter by subject
        subject = self.request.GET.get('subject', '')
        if subject:
            queryset = queryset.filter(subject=subject)

        # Filter by difficulty
        difficulty = self.request.GET.get('difficulty', '')
        if difficulty:
            queryset = queryset.filter(difficulty=difficulty)

        # Sorting
        sort_by = self.request.GET.get('sort', '-created_at')
        valid_sort = [
            'topic', '-topic', 'difficulty', '-difficulty',
            'created_at', '-created_at',
        ]
        if sort_by in valid_sort:
            queryset = queryset.order_by(sort_by)

        return queryset

    def get_context_data(self, **kwargs):
        """Add filter choices and current parameters to context."""
        context = super().get_context_data(**kwargs)
        context['current_search'] = self.request.GET.get('search', '')
        context['current_subject'] = self.request.GET.get('subject', '')
        context['current_difficulty'] = self.request.GET.get(
            'difficulty', ''
        )
        context['current_sort'] = self.request.GET.get('sort', '-created_at')
        return context


class TaskDetailView(DetailView):
    """Display detailed information about a single task."""

    model = Task
    template_name = 'tasks/task_detail.html'
    context_object_name = 'task'

    def get_context_data(self, **kwargs):
        """Add user-specific progress data if user is authenticated."""
        context = super().get_context_data(**kwargs)
        if self.request.user.is_authenticated:
            progress, _ = UserProgress.objects.get_or_create(
                user=self.request.user,
                task=self.object,
            )
            context['user_progress'] = progress
        return context


class TaskCreateView(LoginRequiredMixin, CreateView):
    """Create a new task."""

    model = Task
    form_class = TaskForm
    template_name = 'tasks/task_form.html'
    success_url = reverse_lazy('tasks:task_list')

    def form_valid(self, form):
        """Display a success message after task creation."""
        messages.success(
            self.request,
            f'Задача по теме «{form.cleaned_data["topic"]}» '
            f'успешно создана!',
        )
        return super().form_valid(form)


class TaskUpdateView(LoginRequiredMixin, UpdateView):
    """Edit an existing task."""

    model = Task
    form_class = TaskForm
    template_name = 'tasks/task_form.html'
    success_url = reverse_lazy('tasks:task_list')

    def form_valid(self, form):
        """Display a success message after task update."""
        messages.success(
            self.request,
            f'Задача по теме «{form.cleaned_data["topic"]}» '
            f'успешно обновлена!',
        )
        return super().form_valid(form)


class TaskDeleteView(LoginRequiredMixin, DeleteView):
    """Delete a task."""

    model = Task
    template_name = 'tasks/task_confirm_delete.html'
    success_url = reverse_lazy('tasks:task_list')

    def delete(self, request, *args, **kwargs):
        """Display a success message after task deletion."""
        task = self.get_object()
        messages.success(
            request,
            f'Задача по теме «{task.topic}» удалена.',
        )
        return super().delete(request, *args, **kwargs)


# ── Solve mode ─────────────────────────────────────────────────────────

@login_required
def solve_mode(request):
    """Display the solve mode for a specific task or subject selection."""
    task_id = request.GET.get('task_id', '')
    subject = request.GET.get('subject', '')

    if task_id:
        task = get_object_or_404(Task, id=task_id)
    elif subject:
        # Subject is specified — find a task for that subject
        unmastered_ids = UserProgress.objects.filter(
            user=request.user,
            mastered=True,
        ).values_list('task_id', flat=True)

        queryset = Task.objects.exclude(id__in=unmastered_ids)
        queryset = queryset.filter(subject=subject)

        task = queryset.first()
        if not task:
            messages.info(
                request,
                'Вы решили все задачи по этому предмету! Отличная работа!',
            )
            return redirect('tasks:profile')
    else:
        # No subject specified — show subject selection page
        task = None

    if task is None:
        # Show subject selection
        context = {
            'task': None,
            'chemistry_count': Task.objects.filter(subject='chemistry').count(),
            'biology_count': Task.objects.filter(subject='biology').count(),
        }
        return render(request, 'tasks/solve.html', context)

    form = AnswerForm()
    result = None
    is_correct = None

    if request.method == 'POST':
        form = AnswerForm(request.POST)
        if form.is_valid():
            user_answer = form.cleaned_data['user_answer']
            correct_answer = task.correct_answer

            # Compare answers ignoring case and extra whitespace
            is_correct = (
                user_answer.strip().lower()
                == correct_answer.strip().lower()
            )

            # Update progress
            progress, _ = UserProgress.objects.get_or_create(
                user=request.user,
                task=task,
            )
            progress.times_attempted += 1
            if is_correct:
                progress.correct_answers += 1
                result = 'correct'
                messages.success(request, 'Правильно! Отличная работа!')
            else:
                result = 'wrong'
                messages.error(
                    request,
                    f'Неправильно. Правильный ответ: {task.correct_answer}',
                )

            # Mark as mastered if accuracy >= 80% and attempted >= 3 times
            if (progress.times_attempted >= 3
                    and progress.get_accuracy_percentage() >= 80):
                progress.mastered = True

            progress.save()

    context = {
        'task': task,
        'form': form,
        'result': result,
        'is_correct': is_correct,
        'chemistry_count': Task.objects.filter(subject='chemistry').count(),
        'biology_count': Task.objects.filter(subject='biology').count(),
    }
    return render(request, 'tasks/solve.html', context)


@login_required
def next_task(request):
    """Redirect to the next unmastered task, optionally filtered by subject."""
    subject = request.GET.get('subject', '')

    unmastered_ids = UserProgress.objects.filter(
        user=request.user,
        mastered=True,
    ).values_list('task_id', flat=True)

    queryset = Task.objects.exclude(id__in=unmastered_ids)
    if subject:
        queryset = queryset.filter(subject=subject)

    next_task_obj = queryset.first()

    if next_task_obj:
        return redirect(f'{reverse("tasks:solve_mode")}?task_id={next_task_obj.id}')

    messages.info(request, 'Вы решили все доступные задачи!')
    return redirect('tasks:profile')


# ── User profile ───────────────────────────────────────────────────────

@login_required
def profile(request):
    """Display the user's personal dashboard with statistics."""
    user = request.user

    # Overall statistics
    total_progress = UserProgress.objects.filter(user=user)
    total_attempted = total_progress.aggregate(
        total=Count('times_attempted')
    )['total'] or 0
    total_correct = total_progress.aggregate(
        total=Count('correct_answers')
    )['total'] or 0
    mastered_count = total_progress.filter(mastered=True).count()
    total_tasks = Task.objects.count()

    # Calculate streak
    streak = calculate_streak(user)

    # Calculate points
    points = (mastered_count * 15) + (total_correct * 5)

    # Overall mastery percentage
    mastery_percentage = 0
    if total_tasks > 0:
        mastery_percentage = round((mastered_count / total_tasks) * 100, 1)

    # Subject-specific stats
    chemistry_total = Task.objects.filter(subject='chemistry').count()
    chemistry_mastered = UserProgress.objects.filter(
        user=user,
        task__subject='chemistry',
        mastered=True,
    ).count()
    chemistry_percentage = 0
    if chemistry_total > 0:
        chemistry_percentage = round(
            (chemistry_mastered / chemistry_total) * 100, 1
        )

    biology_total = Task.objects.filter(subject='biology').count()
    biology_mastered = UserProgress.objects.filter(
        user=user,
        task__subject='biology',
        mastered=True,
    ).count()
    biology_percentage = 0
    if biology_total > 0:
        biology_percentage = round(
            (biology_mastered / biology_total) * 100, 1
        )

    # Recent progress for chart (last 7 days)
    recent_progress = get_recent_progress_data(user, days=7)

    # Difficulty breakdown
    difficulty_stats = get_difficulty_progress(user)

    context = {
        'total_attempted': total_attempted,
        'total_correct': total_correct,
        'mastered_count': mastered_count,
        'total_tasks': total_tasks,
        'streak': streak,
        'points': points,
        'mastery_percentage': mastery_percentage,
        'chemistry_total': chemistry_total,
        'chemistry_mastered': chemistry_mastered,
        'chemistry_percentage': chemistry_percentage,
        'biology_total': biology_total,
        'biology_mastered': biology_mastered,
        'biology_percentage': biology_percentage,
        'recent_progress': recent_progress,
        'difficulty_stats': difficulty_stats,
    }
    return render(request, 'tasks/profile.html', context)


def calculate_streak(user):
    """Calculate the current day streak for a user."""
    today = timezone.now().date()
    streak = 0

    progress_records = UserProgress.objects.filter(
        user=user,
        last_attempt__isnull=False,
    ).dates('last_attempt', 'day').order_by('-last_attempt')

    for i, attempt_date in enumerate(progress_records):
        expected_date = today - timedelta(days=i)
        if attempt_date == expected_date:
            streak += 1
        else:
            break

    return streak


def get_recent_progress_data(user, days=7):
    """Get attempt activity for the last N days."""
    today = timezone.now().date()
    data = []

    for i in range(days - 1, -1, -1):
        date = today - timedelta(days=i)

        day_progress = UserProgress.objects.filter(
            user=user,
            last_attempt__date=date,
        ).aggregate(
            attempts=Count('times_attempted'),
            correct=Count('correct_answers'),
        )

        data.append({
            'date': date.strftime('%d.%m'),
            'attempts': day_progress['attempts'] or 0,
            'correct': day_progress['correct'] or 0,
        })

    return data


def get_difficulty_progress(user):
    """Get mastery progress broken down by difficulty."""
    result = []

    for diff_key, diff_label in Task.DIFFICULTY_CHOICES:
        total = Task.objects.filter(difficulty=diff_key).count()
        mastered = UserProgress.objects.filter(
            user=user,
            task__difficulty=diff_key,
            mastered=True,
        ).count()

        if total > 0:
            percentage = round((mastered / total) * 100, 1)
        else:
            percentage = 0

        result.append({
            'key': diff_key,
            'label': diff_label,
            'total': total,
            'mastered': mastered,
            'percentage': percentage,
        })

    return result


# ── Registration view ──────────────────────────────────────────────────

def register(request):
    """Handle user registration."""
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(
                request,
                f'Аккаунт для {user.username} успешно создан! '
                f'Теперь вы можете войти.',
            )
            return redirect('tasks:login')
    else:
        form = CustomUserCreationForm()

    return render(request, 'registration/register.html', {'form': form})
