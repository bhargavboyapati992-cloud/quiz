from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.utils import timezone
from django.http import JsonResponse
import json

from .models import Category, Quiz, Question, QuizAttempt, Answer, UserProfile
from .forms import RegisterForm, QuizForm, QuestionForm, ProfileForm


# ─────────────────────────────────────────────────────
# AUTH VIEWS
# ─────────────────────────────────────────────────────

def register_view(request):
    if request.user.is_authenticated:
        return redirect('home')
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            UserProfile.objects.get_or_create(user=user)
            login(request, user)
            messages.success(request, f'🎉 Welcome, {user.username}! Your account is ready.')
            return redirect('home')
    else:
        form = RegisterForm()
    return render(request, 'quiz/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')
    if request.method == 'POST':
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'👋 Welcome back, {user.username}!')
            return redirect(request.GET.get('next', 'home'))
        else:
            messages.error(request, '❌ Invalid username or password.')
    else:
        form = AuthenticationForm()
    return render(request, 'quiz/login.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('login')


# ─────────────────────────────────────────────────────
# HOME & BROWSE
# ─────────────────────────────────────────────────────

def home_view(request):
    categories = Category.objects.all()
    featured_quizzes = Quiz.objects.filter(is_published=True).order_by('-created_at')[:6]
    stats = {
        'total_quizzes': Quiz.objects.filter(is_published=True).count(),
        'total_categories': categories.count(),
        'total_users': UserProfile.objects.count(),
        'total_attempts': QuizAttempt.objects.filter(completed=True).count(),
    }
    return render(request, 'quiz/home.html', {
        'categories': categories,
        'featured_quizzes': featured_quizzes,
        'stats': stats,
    })


def quiz_list_view(request):
    quizzes = Quiz.objects.filter(is_published=True)
    category_id = request.GET.get('category')
    difficulty = request.GET.get('difficulty')
    search = request.GET.get('search', '').strip()

    if category_id:
        quizzes = quizzes.filter(category_id=category_id)
    if difficulty:
        quizzes = quizzes.filter(difficulty=difficulty)
    if search:
        quizzes = quizzes.filter(Q(title__icontains=search) | Q(description__icontains=search))

    total_count = quizzes.count()
    paginator = Paginator(quizzes, 12)  # 12 quizzes per page
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    # Build query string without 'page' for pagination links
    query_params = request.GET.copy()
    query_params.pop('page', None)
    filter_querystring = query_params.urlencode()

    categories = Category.objects.all()
    return render(request, 'quiz/quiz_list.html', {
        'quizzes': page_obj,
        'page_obj': page_obj,
        'paginator': paginator,
        'filter_querystring': filter_querystring,
        'categories': categories,
        'selected_category': category_id,
        'selected_difficulty': difficulty,
        'search': search,
        'total_count': total_count,
    })


def quiz_detail_view(request, pk):
    quiz = get_object_or_404(Quiz, pk=pk, is_published=True)
    questions = quiz.questions.all()
    user_attempts = []
    if request.user.is_authenticated:
        user_attempts = QuizAttempt.objects.filter(
            user=request.user, quiz=quiz, completed=True
        ).order_by('-completed_at')[:5]
    top_scores = QuizAttempt.objects.filter(
        quiz=quiz, completed=True
    ).order_by('-score')[:10]
    return render(request, 'quiz/quiz_detail.html', {
        'quiz': quiz,
        'questions': questions,
        'user_attempts': user_attempts,
        'top_scores': top_scores,
    })


# ─────────────────────────────────────────────────────
# QUIZ CREATION & MANAGEMENT
# ─────────────────────────────────────────────────────

@login_required
def create_quiz_view(request):
    if request.method == 'POST':
        form = QuizForm(request.POST)
        if form.is_valid():
            quiz = form.save(commit=False)
            quiz.creator = request.user
            quiz.save()
            # Update user profile count
            profile, _ = UserProfile.objects.get_or_create(user=request.user)
            profile.quizzes_created = request.user.created_quizzes.count()
            profile.save()
            messages.success(request, f'✅ Quiz "{quiz.title}" created! Now add some questions.')
            return redirect('add_question', quiz_pk=quiz.pk)
    else:
        form = QuizForm()
    return render(request, 'quiz/create_quiz.html', {'form': form, 'action': 'Create'})


@login_required
def edit_quiz_view(request, pk):
    quiz = get_object_or_404(Quiz, pk=pk, creator=request.user)
    if request.method == 'POST':
        form = QuizForm(request.POST, instance=quiz)
        if form.is_valid():
            form.save()
            messages.success(request, '✅ Quiz updated successfully.')
            return redirect('quiz_manage', pk=quiz.pk)
    else:
        form = QuizForm(instance=quiz)
    return render(request, 'quiz/create_quiz.html', {'form': form, 'quiz': quiz, 'action': 'Edit'})


@login_required
def delete_quiz_view(request, pk):
    quiz = get_object_or_404(Quiz, pk=pk, creator=request.user)
    if request.method == 'POST':
        title = quiz.title
        quiz.delete()
        messages.success(request, f'🗑️ Quiz "{title}" deleted.')
        return redirect('my_quizzes')
    return render(request, 'quiz/confirm_delete.html', {'quiz': quiz})


@login_required
def quiz_manage_view(request, pk):
    quiz = get_object_or_404(Quiz, pk=pk, creator=request.user)
    questions = quiz.questions.all()
    return render(request, 'quiz/quiz_manage.html', {'quiz': quiz, 'questions': questions})


@login_required
def my_quizzes_view(request):
    quizzes = Quiz.objects.filter(creator=request.user).order_by('-created_at')
    return render(request, 'quiz/my_quizzes.html', {'quizzes': quizzes})


# ─────────────────────────────────────────────────────
# QUESTION MANAGEMENT
# ─────────────────────────────────────────────────────

@login_required
def add_question_view(request, quiz_pk):
    quiz = get_object_or_404(Quiz, pk=quiz_pk, creator=request.user)
    if request.method == 'POST':
        form = QuestionForm(request.POST)
        if form.is_valid():
            question = form.save(commit=False)
            question.quiz = quiz
            question.order = quiz.questions.count() + 1
            question.save()
            messages.success(request, f'✅ Question added! Quiz now has {quiz.question_count()} questions.')
            if 'add_another' in request.POST:
                return redirect('add_question', quiz_pk=quiz.pk)
            return redirect('quiz_manage', pk=quiz.pk)
    else:
        form = QuestionForm(initial={'order': quiz.questions.count() + 1})
    return render(request, 'quiz/add_question.html', {'form': form, 'quiz': quiz})


@login_required
def edit_question_view(request, quiz_pk, question_pk):
    quiz = get_object_or_404(Quiz, pk=quiz_pk, creator=request.user)
    question = get_object_or_404(Question, pk=question_pk, quiz=quiz)
    if request.method == 'POST':
        form = QuestionForm(request.POST, instance=question)
        if form.is_valid():
            form.save()
            messages.success(request, '✅ Question updated.')
            return redirect('quiz_manage', pk=quiz.pk)
    else:
        form = QuestionForm(instance=question)
    return render(request, 'quiz/add_question.html', {'form': form, 'quiz': quiz, 'question': question})


@login_required
def delete_question_view(request, quiz_pk, question_pk):
    quiz = get_object_or_404(Quiz, pk=quiz_pk, creator=request.user)
    question = get_object_or_404(Question, pk=question_pk, quiz=quiz)
    if request.method == 'POST':
        question.delete()
        messages.success(request, '🗑️ Question deleted.')
    return redirect('quiz_manage', pk=quiz.pk)


# ─────────────────────────────────────────────────────
# QUIZ TAKING
# ─────────────────────────────────────────────────────

@login_required
def take_quiz_view(request, pk):
    quiz = get_object_or_404(Quiz, pk=pk, is_published=True)
    questions = list(quiz.questions.all())

    if not questions:
        messages.warning(request, '⚠️ This quiz has no questions yet.')
        return redirect('quiz_detail', pk=pk)

    # Create or resume attempt
    attempt, created = QuizAttempt.objects.get_or_create(
        user=request.user, quiz=quiz, completed=False,
        defaults={'started_at': timezone.now()}
    )

    if request.method == 'POST':
        answered_ids = set(attempt.answers.values_list('question_id', flat=True))
        saved = 0
        for question in questions:
            key = f'question_{question.pk}'
            selected = request.POST.get(key)
            if selected and question.pk not in answered_ids:
                Answer.objects.create(
                    attempt=attempt,
                    question=question,
                    selected_option=selected,
                )
                saved += 1

        attempt.complete()
        messages.success(request, f'🎯 Quiz submitted! You scored {attempt.score} points.')
        return redirect('quiz_results', attempt_pk=attempt.pk)

    # Get already-answered question IDs for progress tracking
    answered_ids = set(attempt.answers.values_list('question_id', flat=True))
    return render(request, 'quiz/take_quiz.html', {
        'quiz': quiz,
        'questions': questions,
        'attempt': attempt,
        'answered_ids': answered_ids,
        'time_limit_seconds': quiz.time_limit * 60,
    })


@login_required
def quiz_results_view(request, attempt_pk):
    attempt = get_object_or_404(QuizAttempt, pk=attempt_pk, user=request.user)
    answers = attempt.answers.select_related('question').order_by('question__order')
    return render(request, 'quiz/results.html', {
        'attempt': attempt,
        'answers': answers,
        'quiz': attempt.quiz,
    })


# ─────────────────────────────────────────────────────
# PROFILE & LEADERBOARD
# ─────────────────────────────────────────────────────

@login_required
def profile_view(request, username=None):
    from django.contrib.auth.models import User as AuthUser
    if username:
        user = get_object_or_404(AuthUser, username=username)
    else:
        user = request.user
    profile, _ = UserProfile.objects.get_or_create(user=user)
    attempts = QuizAttempt.objects.filter(user=user, completed=True).order_by('-completed_at')[:10]
    created_quizzes = Quiz.objects.filter(creator=user)

    is_own = (request.user == user)
    form = None
    if is_own and request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, '✅ Profile updated.')
            return redirect('profile')
    elif is_own:
        form = ProfileForm(instance=profile)

    return render(request, 'quiz/profile.html', {
        'profile_user': user,
        'profile': profile,
        'attempts': attempts,
        'created_quizzes': created_quizzes,
        'is_own': is_own,
        'form': form,
    })


def leaderboard_view(request):
    all_users = UserProfile.objects.filter(
        quizzes_taken__gt=0
    ).order_by('-total_score')

    paginator = Paginator(all_users, 15)  # 15 users per page
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    return render(request, 'quiz/leaderboard.html', {
        'top_users': page_obj,
        'page_obj': page_obj,
        'paginator': paginator,
    })
