from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class UserProfile(models.Model):
    """Extended profile for each registered user."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    bio = models.TextField(blank=True)
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    total_score = models.IntegerField(default=0)
    quizzes_taken = models.IntegerField(default=0)
    quizzes_created = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username}'s Profile"

    def update_stats(self):
        attempts = QuizAttempt.objects.filter(user=self.user, completed=True)
        self.quizzes_taken = attempts.count()
        self.total_score = sum(a.score for a in attempts)
        self.save()


class Category(models.Model):
    """Quiz category (e.g. Science, History, Sports)."""
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, default='📚')  # emoji icon
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'Categories'
        ordering = ['name']

    def __str__(self):
        return self.name

    def quiz_count(self):
        return self.quizzes.count()


class Quiz(models.Model):
    """A quiz with multiple questions."""
    DIFFICULTY_CHOICES = [
        ('easy', '🟢 Easy'),
        ('medium', '🟡 Medium'),
        ('hard', '🔴 Hard'),
    ]

    title = models.CharField(max_length=200)
    description = models.TextField()
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name='quizzes')
    creator = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_quizzes')
    difficulty = models.CharField(max_length=10, choices=DIFFICULTY_CHOICES, default='medium')
    time_limit = models.IntegerField(default=10, help_text='Time limit in minutes (0 = no limit)')
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    def question_count(self):
        return self.questions.count()

    def total_points(self):
        return sum(q.points for q in self.questions.all())

    def attempt_count(self):
        return self.attempts.filter(completed=True).count()

    def average_score(self):
        completed = self.attempts.filter(completed=True)
        if not completed.exists():
            return 0
        total = sum(a.percentage() for a in completed)
        return round(total / completed.count(), 1)


class Question(models.Model):
    """A multiple-choice question belonging to a quiz."""
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='questions')
    text = models.TextField()
    option_a = models.CharField(max_length=300)
    option_b = models.CharField(max_length=300)
    option_c = models.CharField(max_length=300)
    option_d = models.CharField(max_length=300)

    CORRECT_CHOICES = [
        ('A', 'Option A'),
        ('B', 'Option B'),
        ('C', 'Option C'),
        ('D', 'Option D'),
    ]
    correct_option = models.CharField(max_length=1, choices=CORRECT_CHOICES)
    explanation = models.TextField(blank=True, help_text='Explanation shown after answering')
    points = models.IntegerField(default=1)
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f"Q{self.order}: {self.text[:60]}..."

    def get_correct_text(self):
        mapping = {
            'A': self.option_a,
            'B': self.option_b,
            'C': self.option_c,
            'D': self.option_d,
        }
        return mapping.get(self.correct_option, '')


class QuizAttempt(models.Model):
    """Records a user's attempt at taking a quiz."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='attempts')
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='attempts')
    score = models.IntegerField(default=0)
    completed = models.BooleanField(default=False)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    time_taken = models.IntegerField(default=0, help_text='Time taken in seconds')

    class Meta:
        ordering = ['-started_at']

    def __str__(self):
        return f"{self.user.username} - {self.quiz.title} ({self.score}pts)"

    def percentage(self):
        total = self.quiz.total_points()
        if total == 0:
            return 0
        return round((self.score / total) * 100, 1)

    def correct_count(self):
        return self.answers.filter(is_correct=True).count()

    def wrong_count(self):
        return self.answers.filter(is_correct=False).count()

    def complete(self):
        self.completed = True
        self.completed_at = timezone.now()
        delta = (self.completed_at - self.started_at).seconds
        self.time_taken = delta
        self.save()
        # Update user profile stats
        try:
            self.user.profile.update_stats()
        except Exception:
            pass


class Answer(models.Model):
    """A user's answer to a specific question within an attempt."""
    attempt = models.ForeignKey(QuizAttempt, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='answers')
    selected_option = models.CharField(max_length=1, blank=True)
    is_correct = models.BooleanField(default=False)
    answered_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Attempt#{self.attempt.id} Q#{self.question.id} -> {self.selected_option} ({'✓' if self.is_correct else '✗'})"

    def save(self, *args, **kwargs):
        # Auto-calculate is_correct
        if self.selected_option:
            self.is_correct = (self.selected_option == self.question.correct_option)
        super().save(*args, **kwargs)
        # Update attempt score
        total = self.attempt.answers.filter(is_correct=True).aggregate(
            total=models.Sum('question__points')
        )['total'] or 0
        self.attempt.score = total
        self.attempt.save()
