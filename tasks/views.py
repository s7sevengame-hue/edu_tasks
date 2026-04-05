"""Views for the tasks application."""
import re
from datetime import timedelta
from urllib.parse import urlencode

import pytz
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import User
from django.db.models import Count, Q, Sum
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
from .mixins import OwnerRequiredMixin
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

        # Filter by category (topic)
        category = self.request.GET.get('category', '')
        if category:
            queryset = queryset.filter(topic=category)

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
        context['current_category'] = self.request.GET.get('category', '')
        context['current_difficulty'] = self.request.GET.get(
            'difficulty', ''
        )
        context['current_sort'] = self.request.GET.get('sort', '-created_at')

        # Get unique topic/category choices with counts
        all_tasks = Task.objects.all()
        categories = (
            all_tasks.values('topic')
            .annotate(count=Count('id'))
            .order_by('topic')
        )
        context['categories'] = categories
        return context


class TaskDetailView(DetailView):
    """Display detailed information about a single task."""

    model = Task
    template_name = 'tasks/task_detail.html'
    context_object_name = 'task'

    def get_context_data(self, **kwargs):
        """Add user-specific progress data if user is authenticated.

        Progress is NOT created here — it is only fetched if it
        already exists.  Creation happens exclusively when the
        user actually submits an answer in solve_mode (POST).
        """
        context = super().get_context_data(**kwargs)
        if self.request.user.is_authenticated:
            progress = UserProgress.objects.filter(
                user=self.request.user,
                task=self.object,
            ).first()
            context['user_progress'] = progress
        return context


class TaskCreateView(LoginRequiredMixin, CreateView):
    """Create a new task."""

    model = Task
    form_class = TaskForm
    template_name = 'tasks/task_form.html'
    success_url = reverse_lazy('tasks:task_list')

    def form_valid(self, form):
        """Set the author to the current user and show success message."""
        form.instance.author = self.request.user
        messages.success(
            self.request,
            f'Задача по теме «{form.cleaned_data["topic"]}» '
            f'успешно создана!',
        )
        return super().form_valid(form)


class TaskUpdateView(LoginRequiredMixin, OwnerRequiredMixin, UpdateView):
    """Edit an existing task. Only the author can edit."""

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


class TaskDeleteView(LoginRequiredMixin, OwnerRequiredMixin, DeleteView):
    """Delete a task. Only the author can delete."""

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

def _normalize_answer(text):
    """Normalize answer text for comparison.

    Converts to lowercase, strips leading/trailing whitespace,
    collapses internal whitespace, and removes common punctuation
    that shouldn't affect answer correctness.
    """
    text = text.strip().lower()
    # Collapse multiple spaces into one
    text = re.sub(r'\s+', ' ', text)
    # Remove spaces around common operators
    text = text.replace(' + ', '+').replace(' +', '+').replace('+ ', '+')
    text = text.replace(' - ', '-').replace(' -', '-').replace('- ', '-')
    text = text.replace(' = ', '=').replace(' =', '=').replace('= ', '=')
    return text


def _extract_question_text(question):
    """Extract question stem without numbered options for radio-button mode."""
    if not question:
        return ''
    parts = re.split(r'\n\s*1\)\s', question, maxsplit=1)
    if len(parts) > 1:
        return parts[0].strip()
    text = re.sub(r'Варианты\s+ответов:\s*', '', question)
    return text.strip()


def _extract_options(question):
    """Extract numbered options as a list of (number, text) tuples."""
    if not question:
        return []
    return re.findall(r'(\d+)\)\s*(.+)', question)


@login_required
def solve_mode(request):
    """Display the solve mode for a specific task or subject selection."""
    task_id = request.GET.get('task_id', '')
    subject = request.GET.get('subject', '')
    category = request.GET.get('category', '')

    if task_id:
        task = get_object_or_404(Task, id=task_id)
    elif subject:
        # Subject is specified — find the next unattempted task
        attempted_ids = UserProgress.objects.filter(
            user=request.user,
            times_attempted__gte=1,
        ).values_list('task_id', flat=True)

        queryset = Task.objects.exclude(id__in=attempted_ids)
        queryset = queryset.filter(subject=subject)
        # Exclude broken tasks (corrupted during PDF extraction)
        queryset = queryset.exclude(difficulty='broken')

        # Filter by category if specified
        if category:
            queryset = queryset.filter(topic=category)

        # Deterministic ordering by id (oldest first)
        task = queryset.order_by('id').first()
        if not task:
            if category:
                messages.info(
                    request,
                    f'Вы решили все задачи по категории «{category}»! '
                    f'Отличная работа!',
                )
            else:
                messages.info(
                    request,
                    'Вы решили все задачи по этому предмету! '
                    'Отличная работа!',
                )
            return redirect('tasks:profile')
    else:
        # No subject specified — show subject selection page
        task = None

    if task is None:
        # Show subject selection with remaining task counts
        attempted_ids = UserProgress.objects.filter(
            user=request.user,
            times_attempted__gte=1,
        ).values_list('task_id', flat=True)

        # Biology categories
        biology_categories = (
            Task.objects.filter(subject='biology')
            .exclude(id__in=attempted_ids)
            .exclude(difficulty='broken')
            .values('topic')
            .annotate(count=Count('id'))
            .order_by('topic')
        )
        biology_total = Task.objects.filter(
            subject='biology'
        ).exclude(difficulty='broken').count()
        biology_remaining = Task.objects.filter(
            subject='biology'
        ).exclude(id__in=attempted_ids).exclude(difficulty='broken').count()

        # Chemistry categories (symmetric with biology)
        chemistry_categories = (
            Task.objects.filter(subject='chemistry')
            .exclude(id__in=attempted_ids)
            .exclude(difficulty='broken')
            .values('topic')
            .annotate(count=Count('id'))
            .order_by('topic')
        )
        chemistry_total = Task.objects.filter(
            subject='chemistry'
        ).exclude(difficulty='broken').count()
        chemistry_remaining = Task.objects.filter(
            subject='chemistry'
        ).exclude(id__in=attempted_ids).exclude(difficulty='broken').count()

        context = {
            'task': None,
            'chemistry_total': chemistry_total,
            'chemistry_remaining': chemistry_remaining,
            'chemistry_categories': chemistry_categories,
            'biology_total': biology_total,
            'biology_remaining': biology_remaining,
            'biology_categories': biology_categories,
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

            # Compare answers with smart normalization
            is_correct = (
                _normalize_answer(user_answer)
                == _normalize_answer(correct_answer)
            )

            # Update progress (only on POST — actual answer submission)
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

    # Calculate progress within this category
    attempted_in_category = Task.objects.filter(
        userprogress__user=request.user,
        userprogress__times_attempted__gte=1,
        subject=task.subject,
        topic=task.topic,
    ).exclude(id=task.id).distinct().count()

    # Total tasks in this category (excluding broken)
    total_count = Task.objects.filter(
        subject=task.subject,
        topic=task.topic,
    ).exclude(difficulty='broken').count()

    # Current position: tasks attempted in category + current task
    current_position = attempted_in_category + 1
    remaining_count = max(0, total_count - current_position)

    # Get previous task ID from session (for "back" button)
    prev_task_id = request.session.get('last_task_id')

    # Store current task ID in session for next "previous" navigation
    request.session['last_task_id'] = task.id

    context = {
        'task': task,
        'form': form,
        'result': result,
        'is_correct': is_correct,
        'chemistry_total': Task.objects.filter(
            subject='chemistry'
        ).exclude(difficulty='broken').count(),
        'biology_total': Task.objects.filter(
            subject='biology'
        ).exclude(difficulty='broken').count(),
        'current_position': current_position,
        'remaining_count': remaining_count,
        'total_count': total_count,
        'prev_task_id': prev_task_id,
        # Extract options for radio-button rendering
        'question_text': _extract_question_text(task.question),
        'question_options': _extract_options(task.question),
    }
    return render(request, 'tasks/solve.html', context)


@login_required
def next_task(request):
    """Redirect to the next unviewed task, filtered by subject/category.

    Uses a hash-based pseudo-random ordering so that each user sees
    tasks in a different (but consistent) order without the
    performance penalty of ``order_by('?')``.
    """
    import hashlib

    subject = request.GET.get('subject', '')
    category = request.GET.get('category', '')
    current_task_id = request.GET.get('current_task_id', '')

    # Exclude tasks that have been viewed (any progress entry exists)
    viewed_ids = UserProgress.objects.filter(
        user=request.user,
    ).values_list('task_id', flat=True)

    queryset = Task.objects.exclude(id__in=viewed_ids)
    # Exclude broken tasks (corrupted during PDF extraction)
    queryset = queryset.exclude(difficulty='broken')

    # Exclude the current task so we get a different one
    if current_task_id:
        queryset = queryset.exclude(id=current_task_id)

    if subject:
        queryset = queryset.filter(subject=subject)
    if category:
        queryset = queryset.filter(topic=category)

    next_task_obj = queryset.first()
    if not next_task_obj:
        messages.info(request, 'Вы решили все доступные задачи!')
        return redirect('tasks:profile')

    # Pseudo-random selection: hash each task id with user's username
    # and pick the one with the smallest hash value.
    # This avoids the expensive order_by('?') while still giving
    # each user a different order.
    seed = f'{request.user.username}-next-task'.encode()
    best_obj = None
    best_hash = None
    for obj in queryset:
        h = int(hashlib.md5(seed + str(obj.id).encode()).hexdigest(), 16)
        if best_hash is None or h < best_hash:
            best_hash = h
            best_obj = obj

    if best_obj:
        next_task_obj = best_obj

    url = reverse('tasks:solve_mode')
    params = {'task_id': next_task_obj.id}
    if category:
        params['category'] = category
    return redirect(f'{url}?{urlencode(params)}')


# ── User profile ───────────────────────────────────────────────────────

@login_required
def profile(request):
    """Display the user's personal dashboard with statistics."""
    user = request.user

    # Overall statistics — use Sum for actual totals
    total_progress = UserProgress.objects.filter(user=user)
    total_attempted = total_progress.aggregate(
        total=Sum('times_attempted')
    )['total'] or 0
    total_correct = total_progress.aggregate(
        total=Sum('correct_answers')
    )['total'] or 0
    mastered_count = total_progress.filter(mastered=True).count()
    total_tasks = Task.objects.count()
    attempted_tasks_count = total_progress.filter(
        times_attempted__gte=1
    ).count()

    # Calculate streak using Moscow time
    streak = calculate_streak(user)

    # Calculate points
    points = (mastered_count * 15) + (total_correct * 5)

    # Overall mastery percentage (based on mastered / total)
    mastery_percentage = 0
    if total_tasks > 0:
        mastery_percentage = round((mastered_count / total_tasks) * 100, 1)

    # Attempted percentage (tasks with at least 1 attempt / total)
    attempted_percentage = 0
    if total_tasks > 0:
        attempted_percentage = round(
            (attempted_tasks_count / total_tasks) * 100, 1
        )

    # Subject-specific stats — use attempted tasks for progress
    chemistry_total = Task.objects.filter(subject='chemistry').count()
    chemistry_attempted = UserProgress.objects.filter(
        user=user,
        task__subject='chemistry',
        times_attempted__gte=1,
    ).count()
    chemistry_mastered = UserProgress.objects.filter(
        user=user,
        task__subject='chemistry',
        mastered=True,
    ).count()
    chemistry_percentage = 0
    if chemistry_total > 0:
        chemistry_percentage = round(
            (chemistry_attempted / chemistry_total) * 100, 1
        )

    biology_total = Task.objects.filter(subject='biology').count()
    biology_attempted = UserProgress.objects.filter(
        user=user,
        task__subject='biology',
        times_attempted__gte=1,
    ).count()
    biology_mastered = UserProgress.objects.filter(
        user=user,
        task__subject='biology',
        mastered=True,
    ).count()
    biology_percentage = 0
    if biology_total > 0:
        biology_percentage = round(
            (biology_attempted / biology_total) * 100, 1
        )

    # Recent progress for chart (last 7 days)
    recent_progress = get_recent_progress_data(user, days=7)

    # Difficulty breakdown
    difficulty_stats = get_difficulty_progress(user)

    context = {
        'total_attempted': total_attempted,
        'total_correct': total_correct,
        'mastered_count': mastered_count,
        'attempted_tasks_count': attempted_tasks_count,
        'total_tasks': total_tasks,
        'streak': streak,
        'points': points,
        'mastery_percentage': mastery_percentage,
        'attempted_percentage': attempted_percentage,
        'chemistry_total': chemistry_total,
        'chemistry_attempted': chemistry_attempted,
        'chemistry_mastered': chemistry_mastered,
        'chemistry_percentage': chemistry_percentage,
        'biology_total': biology_total,
        'biology_attempted': biology_attempted,
        'biology_mastered': biology_mastered,
        'biology_percentage': biology_percentage,
        'recent_progress': recent_progress,
        'difficulty_stats': difficulty_stats,
    }
    return render(request, 'tasks/profile.html', context)


def _get_moscow_now():
    """Get current time in Europe/Moscow timezone."""
    moscow_tz = pytz.timezone('Europe/Moscow')
    utc_now = timezone.now()
    return utc_now.astimezone(moscow_tz)


def calculate_streak(user):
    """Calculate the current day streak for a user using Moscow time."""
    moscow_now = _get_moscow_now()
    today = moscow_now.date()
    streak = 0

    # Get distinct Moscow dates of last attempts
    moscow_dates = set()
    for record in UserProgress.objects.filter(
        user=user,
        last_attempt__isnull=False,
    ):
        if record.last_attempt:
            moscow_date = record.last_attempt.astimezone(
                pytz.timezone('Europe/Moscow')
            ).date()
            moscow_dates.add(moscow_date)

    sorted_dates = sorted(moscow_dates, reverse=True)

    for i, attempt_date in enumerate(sorted_dates):
        expected_date = today - timedelta(days=i)
        if attempt_date == expected_date:
            streak += 1
        else:
            break

    return streak


def get_recent_progress_data(user, days=7):
    """Get attempt activity for the last N days using Moscow time.

    Fetches all UserProgress records in one query and groups them
    in Python instead of running a separate query per day.
    """
    moscow_now = _get_moscow_now()
    today = moscow_now.date()
    moscow_tz = pytz.timezone('Europe/Moscow')

    # Fetch all progress records once
    all_progress = UserProgress.objects.filter(
        user=user,
        last_attempt__isnull=False,
    )

    # Pre-compute date range
    start_date = today - timedelta(days=days - 1)

    # Aggregate by Moscow date in Python
    daily_data = {}
    for record in all_progress:
        if record.last_attempt:
            moscow_date = record.last_attempt.astimezone(moscow_tz).date()
            if start_date <= moscow_date <= today:
                key = moscow_date
                if key not in daily_data:
                    daily_data[key] = {'attempts': 0, 'correct': 0}
                daily_data[key]['attempts'] += record.times_attempted
                daily_data[key]['correct'] += record.correct_answers

    # Build ordered list with zero-fill for missing days
    data = []
    for i in range(days - 1, -1, -1):
        date = today - timedelta(days=i)
        entry = daily_data.get(date, {'attempts': 0, 'correct': 0})
        data.append({
            'date': date.strftime('%d.%m'),
            'attempts': entry['attempts'],
            'correct': entry['correct'],
        })

    return data


def get_difficulty_progress(user):
    """Get progress broken down by difficulty (based on attempted tasks)."""
    result = []

    for diff_key, diff_label in Task.DIFFICULTY_CHOICES:
        total = Task.objects.filter(difficulty=diff_key).count()
        attempted = UserProgress.objects.filter(
            user=user,
            task__difficulty=diff_key,
            times_attempted__gte=1,
        ).count()
        mastered = UserProgress.objects.filter(
            user=user,
            task__difficulty=diff_key,
            mastered=True,
        ).count()

        if total > 0:
            percentage = round((attempted / total) * 100, 1)
        else:
            percentage = 0

        result.append({
            'key': diff_key,
            'label': diff_label,
            'total': total,
            'attempted': attempted,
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


# ── Reset progress ─────────────────────────────────────────────────────

@login_required
def reset_progress(request):
    """Reset all progress data for the current user."""
    if request.method == 'POST':
        deleted_count = UserProgress.objects.filter(
            user=request.user
        ).delete()[0]

        # Also clear the session keys used for navigation
        request.session.pop('last_task_id', None)

        messages.success(
            request,
            f'Прогресс обнулён. Удалено записей: {deleted_count}.',
        )
        return redirect('tasks:profile')

    return redirect('tasks:profile')
