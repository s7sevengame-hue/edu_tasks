"""Forms for the tasks application."""
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Task


class TaskForm(forms.ModelForm):
    """Form for creating and editing tasks."""

    class Meta:
        model = Task
        fields = [
            'subject',
            'topic',
            'question',
            'correct_answer',
            'explanation',
            'difficulty',
        ]
        labels = {
            'subject': 'Предмет',
            'topic': 'Тема',
            'question': 'Условие задачи',
            'correct_answer': 'Правильный ответ',
            'explanation': 'Объяснение/решение (необязательно)',
            'difficulty': 'Сложность',
        }
        widgets = {
            'subject': forms.Select(attrs={'class': 'form-select'}),
            'topic': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Введите тему задачи...',
                }
            ),
            'question': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 4,
                    'placeholder': 'Введите условие задачи...',
                }
            ),
            'correct_answer': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 2,
                    'placeholder': 'Введите правильный ответ...',
                }
            ),
            'explanation': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 4,
                    'placeholder': 'Введите подробное решение (необязательно)...',
                }
            ),
            'difficulty': forms.Select(attrs={'class': 'form-select'}),
        }

    def clean_topic(self):
        """Validate that the topic is not empty or too short."""
        data = self.cleaned_data['topic'].strip()
        if len(data) < 3:
            raise forms.ValidationError(
                'Тема должна содержать минимум 3 символа.'
            )
        return data

    def clean_question(self):
        """Validate that the question is not empty or too short."""
        data = self.cleaned_data['question'].strip()
        if len(data) < 10:
            raise forms.ValidationError(
                'Условие задачи должно содержать минимум 10 символов.'
            )
        return data

    def clean_correct_answer(self):
        """Validate that the correct answer is not empty."""
        data = self.cleaned_data['correct_answer'].strip()
        if len(data) < 2:
            raise forms.ValidationError(
                'Правильный ответ должен содержать минимум 2 символа.'
            )
        return data

    def clean_explanation(self):
        """Clean and validate the explanation if provided."""
        data = self.cleaned_data['explanation'].strip()
        if data and len(data) < 5:
            raise forms.ValidationError(
                'Объяснение должно содержать минимум 5 символов.'
            )
        return data


class AnswerForm(forms.Form):
    """Form for submitting an answer to a task."""

    user_answer = forms.CharField(
        label='Ваш ответ',
        widget=forms.TextInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'Введите ваш ответ...',
            }
        ),
    )

    def clean_user_answer(self):
        """Validate that the answer is not empty."""
        data = self.cleaned_data['user_answer'].strip()
        if not data:
            raise forms.ValidationError('Ответ не может быть пустым.')
        return data


class CustomUserCreationForm(UserCreationForm):
    """Custom registration form with email field."""

    email = forms.EmailField(
        required=True,
        label='Электронная почта',
        widget=forms.EmailInput(
            attrs={
                'class': 'form-control',
                'placeholder': 'example@mail.com',
            }
        ),
    )

    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2']
        labels = {
            'username': 'Имя пользователя',
        }
        widgets = {
            'username': forms.TextInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Введите имя пользователя...',
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        """Add Bootstrap classes to password fields."""
        super().__init__(*args, **kwargs)
        self.fields['password1'].widget.attrs.update({
            'class': 'form-control',
        })
        self.fields['password2'].widget.attrs.update({
            'class': 'form-control',
        })

    def clean_username(self):
        """Validate that username is not too short."""
        data = self.cleaned_data['username']
        if len(data) < 3:
            raise forms.ValidationError(
                'Имя пользователя должно содержать минимум 3 символа.'
            )
        return data
