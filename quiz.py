"""
Comprehensive unit tests for the QuizMaster platform.

Coverage:
  - Models: UserProfile, Category, Quiz, Question, QuizAttempt, Answer
  - Auth Views: register, login, logout
  - Browse Views: home, quiz_list (with filters + pagination), quiz_detail
  - Management Views: create/edit/delete quiz, add/edit/delete question, my_quizzes
  - Quiz Taking: take_quiz, quiz_results
  - Profile & Leaderboard: profile, leaderboard (pagination)
  - Permission Guards: login_required views redirect unauthenticated users
"""

from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from django.utils import timezone

from .models import Category, Quiz, Question, QuizAttempt, Answer, UserProfile


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def make_user(username='testuser', password='testpass123'):
    """Create a User + UserProfile and return (user, password)."""
    user = User.objects.create_user(username=username, password=password)
    UserProfile.objects.get_or_create(user=user)
    return user, password


def make_category(name='Science', icon='🔬'):
    return Category.objects.create(name=name, icon=icon)


def make_quiz(creator, category=None, published=True, difficulty='medium', title='Test Quiz'):
    return Quiz.objects.create(
        title=title,
        description='A sample test quiz.',
        creator=creator,
        category=category,
        difficulty=difficulty,
        time_limit=5,
        is_published=published,
    )


def make_question(quiz, text='What is 2+2?', correct='A', points=1):
    return Question.objects.create(
        quiz=quiz,
        text=text,
        option_a='4',
        option_b='3',
        option_c='5',
        option_d='6',
        correct_option=correct,
        points=points,
        order=quiz.questions.count() + 1,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Model Tests
# ─────────────────────────────────────────────────────────────────────────────

class UserProfileModelTest(TestCase):
    def setUp(self):
        self.user, _ = make_user()
        self.profile = UserProfile.objects.get(user=self.user)

    def test_str(self):
        self.assertIn(self.user.username, str(self.profile))

    def test_defaults(self):
        self.assertEqual(self.profile.total_score, 0)
        self.assertEqual(self.profile.quizzes_taken, 0)
        self.assertEqual(self.profile.quizzes_created, 0)

    def test_update_stats(self):
        cat = make_category()
        quiz = make_quiz(self.user, category=cat)
        make_question(quiz)
        attempt = QuizAttempt.objects.create(user=self.user, quiz=quiz, completed=True, score=5)
        self.profile.update_stats()
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.quizzes_taken, 1)
        self.assertEqual(self.profile.total_score, 5)


class CategoryModelTest(TestCase):
    def test_str_and_quiz_count(self):
        user, _ = make_user()
        cat = make_category('History', '📜')
        self.assertEqual(str(cat), 'History')
        self.assertEqual(cat.quiz_count(), 0)
        make_quiz(user, category=cat)
        self.assertEqual(cat.quiz_count(), 1)


class QuizModelTest(TestCase):
    def setUp(self):
        self.user, _ = make_user()
        self.quiz = make_quiz(self.user)

    def test_str(self):
        self.assertEqual(str(self.quiz), 'Test Quiz')

    def test_question_count_and_total_points(self):
        self.assertEqual(self.quiz.question_count(), 0)
        make_question(self.quiz, points=3)
        make_question(self.quiz, text='Q2', points=2)
        self.assertEqual(self.quiz.question_count(), 2)
        self.assertEqual(self.quiz.total_points(), 5)

    def test_attempt_count_and_average_score(self):
        make_question(self.quiz, points=10)
        self.assertEqual(self.quiz.attempt_count(), 0)
        self.assertEqual(self.quiz.average_score(), 0)
        QuizAttempt.objects.create(user=self.user, quiz=self.quiz, completed=True, score=10)
        self.assertEqual(self.quiz.attempt_count(), 1)
        self.assertEqual(self.quiz.average_score(), 100.0)


class QuestionModelTest(TestCase):
    def test_get_correct_text(self):
        user, _ = make_user()
        quiz = make_quiz(user)
        q = make_question(quiz, correct='A')
        self.assertEqual(q.get_correct_text(), '4')


class QuizAttemptModelTest(TestCase):
    def setUp(self):
        self.user, _ = make_user()
        self.quiz = make_quiz(self.user)
        self.q = make_question(self.quiz, points=10)

    def test_percentage_zero_when_no_points(self):
        quiz2 = make_quiz(self.user, title='Empty')
        attempt = QuizAttempt.objects.create(user=self.user, quiz=quiz2)
        self.assertEqual(attempt.percentage(), 0)

    def test_complete_sets_timestamps(self):
        attempt = QuizAttempt.objects.create(user=self.user, quiz=self.quiz)
        self.assertFalse(attempt.completed)
        attempt.complete()
        attempt.refresh_from_db()
        self.assertTrue(attempt.completed)
        self.assertIsNotNone(attempt.completed_at)

    def test_correct_and_wrong_count(self):
        attempt = QuizAttempt.objects.create(user=self.user, quiz=self.quiz)
        Answer.objects.create(attempt=attempt, question=self.q, selected_option='A')
        self.assertEqual(attempt.correct_count(), 1)
        self.assertEqual(attempt.wrong_count(), 0)


class AnswerModelTest(TestCase):
    def test_is_correct_auto_calculated(self):
        user, _ = make_user()
        quiz = make_quiz(user)
        q = make_question(quiz, correct='B')
        attempt = QuizAttempt.objects.create(user=user, quiz=quiz)
        ans = Answer.objects.create(attempt=attempt, question=q, selected_option='B')
        self.assertTrue(ans.is_correct)

    def test_is_wrong_auto_calculated(self):
        user, _ = make_user()
        quiz = make_quiz(user)
        q = make_question(quiz, correct='A')
        attempt = QuizAttempt.objects.create(user=user, quiz=quiz)
        ans = Answer.objects.create(attempt=attempt, question=q, selected_option='C')
        self.assertFalse(ans.is_correct)

    def test_attempt_score_updated_on_save(self):
        user, _ = make_user()
        quiz = make_quiz(user)
        q = make_question(quiz, correct='A', points=5)
        attempt = QuizAttempt.objects.create(user=user, quiz=quiz)
        Answer.objects.create(attempt=attempt, question=q, selected_option='A')
        attempt.refresh_from_db()
        self.assertEqual(attempt.score, 5)


# ─────────────────────────────────────────────────────────────────────────────
# Auth View Tests
# ─────────────────────────────────────────────────────────────────────────────

class AuthViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user, self.password = make_user()

    def test_register_page_loads(self):
        response = self.client.get(reverse('register'))
        self.assertEqual(response.status_code, 200)

    def test_register_creates_user(self):
        response = self.client.post(reverse('register'), {
            'username': 'newuser',
            'password1': 'StrongPass!99',
            'password2': 'StrongPass!99',
        })
        self.assertTrue(User.objects.filter(username='newuser').exists())

    def test_login_page_loads(self):
        response = self.client.get(reverse('login'))
        self.assertEqual(response.status_code, 200)

    def test_login_valid_credentials(self):
        response = self.client.post(reverse('login'), {
            'username': self.user.username,
            'password': self.password,
        })
        self.assertRedirects(response, reverse('home'))

    def test_login_invalid_credentials(self):
        response = self.client.post(reverse('login'), {
            'username': self.user.username,
            'password': 'wrongpassword',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Invalid')

    def test_logout_redirects(self):
        self.client.login(username=self.user.username, password=self.password)
        response = self.client.get(reverse('logout'))
        self.assertRedirects(response, reverse('login'))

    def test_authenticated_user_redirected_from_login(self):
        self.client.login(username=self.user.username, password=self.password)
        response = self.client.get(reverse('login'))
        self.assertRedirects(response, reverse('home'))


# ─────────────────────────────────────────────────────────────────────────────
# Home & Browse View Tests
# ─────────────────────────────────────────────────────────────────────────────

class HomeViewTest(TestCase):
    def test_home_loads(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'quiz/home.html')

    def test_home_context_stats(self):
        response = self.client.get(reverse('home'))
        self.assertIn('stats', response.context)
        self.assertIn('featured_quizzes', response.context)


class QuizListViewTest(TestCase):
    def setUp(self):
        self.user, self.password = make_user()
        self.cat = make_category()
        self.q1 = make_quiz(self.user, category=self.cat, title='Python Basics', difficulty='easy')
        self.q2 = make_quiz(self.user, category=self.cat, title='Django Advanced', difficulty='hard')
        self.unpublished = make_quiz(self.user, published=False, title='Draft Quiz')

    def test_list_loads(self):
        response = self.client.get(reverse('quiz_list'))
        self.assertEqual(response.status_code, 200)

    def test_only_published_quizzes_shown(self):
        response = self.client.get(reverse('quiz_list'))
        titles = [q.title for q in response.context['quizzes']]
        self.assertIn('Python Basics', titles)
        self.assertNotIn('Draft Quiz', titles)

    def test_search_filter(self):
        response = self.client.get(reverse('quiz_list'), {'search': 'python'})
        titles = [q.title for q in response.context['quizzes']]
        self.assertIn('Python Basics', titles)
        self.assertNotIn('Django Advanced', titles)

    def test_difficulty_filter(self):
        response = self.client.get(reverse('quiz_list'), {'difficulty': 'hard'})
        titles = [q.title for q in response.context['quizzes']]
        self.assertIn('Django Advanced', titles)
        self.assertNotIn('Python Basics', titles)

    def test_pagination_context(self):
        response = self.client.get(reverse('quiz_list'))
        self.assertIn('page_obj', response.context)
        self.assertIn('paginator', response.context)


class QuizDetailViewTest(TestCase):
    def setUp(self):
        self.user, self.password = make_user()
        self.quiz = make_quiz(self.user)

    def test_detail_loads(self):
        response = self.client.get(reverse('quiz_detail', args=[self.quiz.pk]))
        self.assertEqual(response.status_code, 200)

    def test_unpublished_returns_404(self):
        draft = make_quiz(self.user, published=False, title='Draft')
        response = self.client.get(reverse('quiz_detail', args=[draft.pk]))
        self.assertEqual(response.status_code, 404)


# ─────────────────────────────────────────────────────────────────────────────
# Quiz Management View Tests
# ─────────────────────────────────────────────────────────────────────────────

class QuizManagementViewTest(TestCase):
    def setUp(self):
        self.user, self.password = make_user()
        self.client.login(username=self.user.username, password=self.password)
        self.cat = make_category()
        self.quiz = make_quiz(self.user, category=self.cat)

    def test_create_quiz_get(self):
        response = self.client.get(reverse('create_quiz'))
        self.assertEqual(response.status_code, 200)

    def test_create_quiz_post(self):
        response = self.client.post(reverse('create_quiz'), {
            'title': 'New Quiz',
            'description': 'A brand new quiz',
            'category': self.cat.pk,
            'difficulty': 'easy',
            'time_limit': 10,
            'is_published': True,
        })
        self.assertTrue(Quiz.objects.filter(title='New Quiz').exists())

    def test_edit_quiz(self):
        response = self.client.post(reverse('edit_quiz', args=[self.quiz.pk]), {
            'title': 'Updated Title',
            'description': self.quiz.description,
            'difficulty': 'hard',
            'time_limit': 15,
        })
        self.quiz.refresh_from_db()
        self.assertEqual(self.quiz.title, 'Updated Title')

    def test_delete_quiz(self):
        response = self.client.post(reverse('delete_quiz', args=[self.quiz.pk]))
        self.assertFalse(Quiz.objects.filter(pk=self.quiz.pk).exists())

    def test_my_quizzes_shows_own(self):
        response = self.client.get(reverse('my_quizzes'))
        self.assertEqual(response.status_code, 200)
        self.assertIn(self.quiz, response.context['quizzes'])

    def test_other_user_cannot_edit(self):
        other, pw = make_user('otheruser')
        self.client.login(username='otheruser', password=pw)
        response = self.client.get(reverse('edit_quiz', args=[self.quiz.pk]))
        self.assertEqual(response.status_code, 404)


class QuestionManagementViewTest(TestCase):
    def setUp(self):
        self.user, self.password = make_user()
        self.client.login(username=self.user.username, password=self.password)
        self.quiz = make_quiz(self.user)

    def test_add_question(self):
        response = self.client.post(reverse('add_question', args=[self.quiz.pk]), {
            'text': 'What is Django?',
            'option_a': 'A framework',
            'option_b': 'A language',
            'option_c': 'A database',
            'option_d': 'An OS',
            'correct_option': 'A',
            'explanation': 'Django is a Python web framework.',
            'points': 1,
            'order': 1,
        })
        self.assertEqual(self.quiz.questions.count(), 1)

    def test_delete_question(self):
        q = make_question(self.quiz)
        self.client.post(reverse('delete_question', args=[self.quiz.pk, q.pk]))
        self.assertEqual(self.quiz.questions.count(), 0)


# ─────────────────────────────────────────────────────────────────────────────
# Quiz Taking Tests
# ─────────────────────────────────────────────────────────────────────────────

class QuizTakingViewTest(TestCase):
    def setUp(self):
        self.user, self.password = make_user()
        self.client.login(username=self.user.username, password=self.password)
        self.quiz = make_quiz(self.user)
        self.q1 = make_question(self.quiz, correct='A', points=5)
        self.q2 = make_question(self.quiz, text='What is 3*3?', correct='B', points=5)

    def test_take_quiz_get(self):
        response = self.client.get(reverse('take_quiz', args=[self.quiz.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertIn('questions', response.context)

    def test_take_quiz_post_correct_answers(self):
        response = self.client.post(reverse('take_quiz', args=[self.quiz.pk]), {
            f'question_{self.q1.pk}': 'A',
            f'question_{self.q2.pk}': 'B',
        })
        attempt = QuizAttempt.objects.filter(user=self.user, quiz=self.quiz, completed=True).first()
        self.assertIsNotNone(attempt)
        self.assertEqual(attempt.score, 10)

    def test_take_quiz_no_questions_redirects(self):
        empty_quiz = make_quiz(self.user, title='Empty Quiz')
        response = self.client.get(reverse('take_quiz', args=[empty_quiz.pk]))
        self.assertRedirects(response, reverse('quiz_detail', args=[empty_quiz.pk]))

    def test_results_view(self):
        attempt = QuizAttempt.objects.create(user=self.user, quiz=self.quiz, completed=True, score=5)
        response = self.client.get(reverse('quiz_results', args=[attempt.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'quiz/results.html')

    def test_results_other_user_cannot_view(self):
        other, pw = make_user('other2')
        attempt = QuizAttempt.objects.create(user=other, quiz=self.quiz, completed=True, score=5)
        response = self.client.get(reverse('quiz_results', args=[attempt.pk]))
        self.assertEqual(response.status_code, 404)


# ─────────────────────────────────────────────────────────────────────────────
# Profile & Leaderboard Tests
# ─────────────────────────────────────────────────────────────────────────────

class ProfileViewTest(TestCase):
    def setUp(self):
        self.user, self.password = make_user()
        self.client.login(username=self.user.username, password=self.password)

    def test_own_profile_loads(self):
        response = self.client.get(reverse('profile'))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['is_own'])

    def test_other_profile_loads(self):
        other, _ = make_user('other3')
        response = self.client.get(reverse('user_profile', args=[other.username]))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context['is_own'])

    def test_nonexistent_profile_returns_404(self):
        response = self.client.get(reverse('user_profile', args=['nobody']))
        self.assertEqual(response.status_code, 404)


class LeaderboardViewTest(TestCase):
    def test_leaderboard_loads(self):
        response = self.client.get(reverse('leaderboard'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'quiz/leaderboard.html')

    def test_leaderboard_pagination_context(self):
        response = self.client.get(reverse('leaderboard'))
        self.assertIn('page_obj', response.context)
        self.assertIn('paginator', response.context)

    def test_leaderboard_ordering(self):
        u1, _ = make_user('player1')
        u2, _ = make_user('player2')
        p1 = UserProfile.objects.get(user=u1)
        p2 = UserProfile.objects.get(user=u2)
        p1.total_score = 100
        p1.quizzes_taken = 1
        p1.save()
        p2.total_score = 50
        p2.quizzes_taken = 1
        p2.save()
        response = self.client.get(reverse('leaderboard'))
        users = list(response.context['top_users'])
        self.assertEqual(users[0].user.username, 'player1')


# ─────────────────────────────────────────────────────────────────────────────
# Permission / Login Required Tests
# ─────────────────────────────────────────────────────────────────────────────

class LoginRequiredTest(TestCase):
    """All @login_required views must redirect anonymous users to /login/."""

    def setUp(self):
        self.owner, pw = make_user('owner')
        self.quiz = make_quiz(self.owner)
        self.q = make_question(self.quiz)
        self.attempt = QuizAttempt.objects.create(user=self.owner, quiz=self.quiz, completed=True)

    def _assert_redirects_to_login(self, url):
        response = self.client.get(url)
        self.assertIn(response.status_code, [301, 302])
        self.assertIn('/login/', response['Location'])

    def test_create_quiz_requires_login(self):
        self._assert_redirects_to_login(reverse('create_quiz'))

    def test_edit_quiz_requires_login(self):
        self._assert_redirects_to_login(reverse('edit_quiz', args=[self.quiz.pk]))

    def test_delete_quiz_requires_login(self):
        self._assert_redirects_to_login(reverse('delete_quiz', args=[self.quiz.pk]))

    def test_quiz_manage_requires_login(self):
        self._assert_redirects_to_login(reverse('quiz_manage', args=[self.quiz.pk]))

    def test_my_quizzes_requires_login(self):
        self._assert_redirects_to_login(reverse('my_quizzes'))

    def test_add_question_requires_login(self):
        self._assert_redirects_to_login(reverse('add_question', args=[self.quiz.pk]))

    def test_take_quiz_requires_login(self):
        self._assert_redirects_to_login(reverse('take_quiz', args=[self.quiz.pk]))

    def test_quiz_results_requires_login(self):
        self._assert_redirects_to_login(reverse('quiz_results', args=[self.attempt.pk]))

    def test_profile_requires_login(self):
        self._assert_redirects_to_login(reverse('profile'))
