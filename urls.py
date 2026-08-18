from django.urls import path
from . import views

urlpatterns = [
    # ── Auth ──────────────────────────────────────────
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # ── Home & Browse ─────────────────────────────────
    path('', views.home_view, name='home'),
    path('quizzes/', views.quiz_list_view, name='quiz_list'),
    path('quizzes/<int:pk>/', views.quiz_detail_view, name='quiz_detail'),

    # ── Quiz Management ───────────────────────────────
    path('quizzes/create/', views.create_quiz_view, name='create_quiz'),
    path('quizzes/<int:pk>/edit/', views.edit_quiz_view, name='edit_quiz'),
    path('quizzes/<int:pk>/delete/', views.delete_quiz_view, name='delete_quiz'),
    path('quizzes/<int:pk>/manage/', views.quiz_manage_view, name='quiz_manage'),
    path('my-quizzes/', views.my_quizzes_view, name='my_quizzes'),

    # ── Questions ─────────────────────────────────────
    path('quizzes/<int:quiz_pk>/questions/add/', views.add_question_view, name='add_question'),
    path('quizzes/<int:quiz_pk>/questions/<int:question_pk>/edit/', views.edit_question_view, name='edit_question'),
    path('quizzes/<int:quiz_pk>/questions/<int:question_pk>/delete/', views.delete_question_view, name='delete_question'),

    # ── Quiz Taking ───────────────────────────────────
    path('quizzes/<int:pk>/take/', views.take_quiz_view, name='take_quiz'),
    path('attempts/<int:attempt_pk>/results/', views.quiz_results_view, name='quiz_results'),

    # ── Profile & Leaderboard ─────────────────────────
    path('profile/', views.profile_view, name='profile'),
    path('profile/<str:username>/', views.profile_view, name='user_profile'),
    path('leaderboard/', views.leaderboard_view, name='leaderboard'),
]
