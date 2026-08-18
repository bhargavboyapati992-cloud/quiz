"""REST API URL patterns for the quiz platform."""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import api_views

router = DefaultRouter()
router.register(r'categories', api_views.CategoryViewSet, basename='api-category')
router.register(r'quizzes', api_views.QuizViewSet, basename='api-quiz')
router.register(r'attempts', api_views.AttemptViewSet, basename='api-attempt')

urlpatterns = [
    path('', include(router.urls)),
    path('leaderboard/', api_views.LeaderboardAPIView.as_view(), name='api-leaderboard'),
    path('quizzes/<int:quiz_pk>/submit/', api_views.SubmitAttemptAPIView.as_view(), name='api-submit'),
]
