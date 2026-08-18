from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Category, Quiz, Question, QuizAttempt, Answer, UserProfile


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'date_joined']


class CategorySerializer(serializers.ModelSerializer):
    quiz_count = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ['id', 'name', 'description', 'icon', 'quiz_count']

    def get_quiz_count(self, obj):
        return obj.quizzes.filter(is_published=True).count()


class QuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Question
        fields = ['id', 'text', 'option_a', 'option_b', 'option_c', 'option_d',
                  'correct_option', 'explanation', 'points', 'order']
        extra_kwargs = {
            'correct_option': {'write_only': False},
        }


class QuestionPublicSerializer(serializers.ModelSerializer):
    """Serializer for questions without revealing the correct answer."""
    class Meta:
        model = Question
        fields = ['id', 'text', 'option_a', 'option_b', 'option_c', 'option_d', 'points', 'order']


class QuizListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    creator_name = serializers.CharField(source='creator.username', read_only=True)
    question_count = serializers.SerializerMethodField()
    attempt_count = serializers.SerializerMethodField()
    average_score = serializers.SerializerMethodField()

    class Meta:
        model = Quiz
        fields = ['id', 'title', 'description', 'category_name', 'creator_name',
                  'difficulty', 'time_limit', 'question_count', 'attempt_count',
                  'average_score', 'created_at']

    def get_question_count(self, obj):
        return obj.question_count()

    def get_attempt_count(self, obj):
        return obj.attempt_count()

    def get_average_score(self, obj):
        return obj.average_score()


class QuizDetailSerializer(QuizListSerializer):
    questions = QuestionPublicSerializer(many=True, read_only=True)

    class Meta(QuizListSerializer.Meta):
        fields = QuizListSerializer.Meta.fields + ['questions']


class AnswerSerializer(serializers.ModelSerializer):
    question_text = serializers.CharField(source='question.text', read_only=True)
    correct_option = serializers.CharField(source='question.correct_option', read_only=True)
    correct_text = serializers.SerializerMethodField()

    class Meta:
        model = Answer
        fields = ['id', 'question', 'question_text', 'selected_option',
                  'is_correct', 'correct_option', 'correct_text']

    def get_correct_text(self, obj):
        return obj.question.get_correct_text()


class QuizAttemptSerializer(serializers.ModelSerializer):
    quiz_title = serializers.CharField(source='quiz.title', read_only=True)
    user_name = serializers.CharField(source='user.username', read_only=True)
    percentage = serializers.SerializerMethodField()
    correct_count = serializers.SerializerMethodField()
    answers = AnswerSerializer(many=True, read_only=True)

    class Meta:
        model = QuizAttempt
        fields = ['id', 'quiz', 'quiz_title', 'user_name', 'score',
                  'percentage', 'correct_count', 'completed',
                  'started_at', 'completed_at', 'time_taken', 'answers']

    def get_percentage(self, obj):
        return obj.percentage()

    def get_correct_count(self, obj):
        return obj.correct_count()


class LeaderboardSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username')
    quizzes_taken = serializers.IntegerField()
    total_score = serializers.IntegerField()

    class Meta:
        model = UserProfile
        fields = ['username', 'total_score', 'quizzes_taken']
