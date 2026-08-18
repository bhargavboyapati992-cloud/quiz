from rest_framework import viewsets, permissions, generics, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.utils import timezone

from .models import Category, Quiz, Question, QuizAttempt, Answer, UserProfile
from .serializers import (
    CategorySerializer, QuizListSerializer, QuizDetailSerializer,
    QuizAttemptSerializer, LeaderboardSerializer
)


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    """List and retrieve quiz categories."""
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]


class QuizViewSet(viewsets.ModelViewSet):
    """Full CRUD for quizzes (create/edit only for owners)."""
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        qs = Quiz.objects.filter(is_published=True)
        category = self.request.query_params.get('category')
        difficulty = self.request.query_params.get('difficulty')
        search = self.request.query_params.get('search')
        if category:
            qs = qs.filter(category__name__icontains=category)
        if difficulty:
            qs = qs.filter(difficulty=difficulty)
        if search:
            qs = qs.filter(title__icontains=search)
        return qs

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return QuizDetailSerializer
        return QuizListSerializer

    def perform_create(self, serializer):
        serializer.save(creator=self.request.user)

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [permissions.IsAuthenticated()]
        return [permissions.AllowAny()]

    @action(detail=True, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def my_attempts(self, request, pk=None):
        """Get current user's attempts for this quiz."""
        quiz = self.get_object()
        attempts = QuizAttempt.objects.filter(user=request.user, quiz=quiz, completed=True)
        serializer = QuizAttemptSerializer(attempts, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['get'], permission_classes=[permissions.AllowAny])
    def leaderboard(self, request, pk=None):
        """Get top 10 scores for a specific quiz."""
        quiz = self.get_object()
        top = QuizAttempt.objects.filter(quiz=quiz, completed=True).order_by('-score')[:10]
        serializer = QuizAttemptSerializer(top, many=True)
        return Response(serializer.data)


class AttemptViewSet(viewsets.ReadOnlyModelViewSet):
    """View quiz attempts (only own attempts)."""
    serializer_class = QuizAttemptSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return QuizAttempt.objects.filter(user=self.request.user, completed=True)


class LeaderboardAPIView(generics.ListAPIView):
    """Global leaderboard — top users by total score."""
    serializer_class = LeaderboardSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        return UserProfile.objects.filter(quizzes_taken__gt=0).order_by('-total_score')[:20]


class SubmitAttemptAPIView(generics.CreateAPIView):
    """
    Submit answers for a quiz via API.
    POST /api/quizzes/<quiz_pk>/submit/
    Body: {"answers": {"<question_id>": "<A|B|C|D>", ...}}
    """
    permission_classes = [permissions.IsAuthenticated]

    def create(self, request, quiz_pk):
        quiz = Quiz.objects.get(pk=quiz_pk, is_published=True)
        answers_data = request.data.get('answers', {})

        attempt = QuizAttempt.objects.create(
            user=request.user,
            quiz=quiz,
            started_at=timezone.now(),
        )

        for question_id, selected in answers_data.items():
            try:
                question = Question.objects.get(pk=int(question_id), quiz=quiz)
                Answer.objects.create(
                    attempt=attempt,
                    question=question,
                    selected_option=selected.upper(),
                )
            except (Question.DoesNotExist, ValueError):
                continue

        attempt.complete()
        serializer = QuizAttemptSerializer(attempt)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
