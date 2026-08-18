from django.contrib import admin
from .models import UserProfile, Category, Quiz, Question, QuizAttempt, Answer


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'total_score', 'quizzes_taken', 'quizzes_created', 'created_at')
    search_fields = ('user__username', 'user__email')
    readonly_fields = ('total_score', 'quizzes_taken', 'quizzes_created', 'created_at')


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'icon', 'quiz_count', 'created_at')
    search_fields = ('name',)
    readonly_fields = ('created_at',)


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 1
    fields = ('text', 'option_a', 'option_b', 'option_c', 'option_d', 'correct_option', 'points', 'order')


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ('title', 'creator', 'category', 'difficulty', 'is_published',
                    'question_count', 'attempt_count', 'created_at')
    list_filter = ('difficulty', 'is_published', 'category')
    search_fields = ('title', 'creator__username')
    readonly_fields = ('created_at', 'updated_at')
    inlines = [QuestionInline]
    actions = ['publish_quizzes', 'unpublish_quizzes']

    def publish_quizzes(self, request, queryset):
        queryset.update(is_published=True)
        self.message_user(request, f'{queryset.count()} quizzes published.')
    publish_quizzes.short_description = 'Publish selected quizzes'

    def unpublish_quizzes(self, request, queryset):
        queryset.update(is_published=False)
        self.message_user(request, f'{queryset.count()} quizzes unpublished.')
    unpublish_quizzes.short_description = 'Unpublish selected quizzes'


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('quiz', 'text_short', 'correct_option', 'points', 'order')
    list_filter = ('quiz__difficulty', 'correct_option')
    search_fields = ('text', 'quiz__title')

    def text_short(self, obj):
        return obj.text[:60] + '...' if len(obj.text) > 60 else obj.text
    text_short.short_description = 'Question'


class AnswerInline(admin.TabularInline):
    model = Answer
    extra = 0
    readonly_fields = ('question', 'selected_option', 'is_correct', 'answered_at')


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = ('user', 'quiz', 'score', 'percentage', 'completed', 'started_at', 'time_taken_fmt')
    list_filter = ('completed', 'quiz__difficulty')
    search_fields = ('user__username', 'quiz__title')
    readonly_fields = ('started_at', 'completed_at', 'time_taken')
    inlines = [AnswerInline]

    def time_taken_fmt(self, obj):
        if obj.time_taken:
            mins = obj.time_taken // 60
            secs = obj.time_taken % 60
            return f'{mins}m {secs}s'
        return '-'
    time_taken_fmt.short_description = 'Time Taken'


@admin.register(Answer)
class AnswerAdmin(admin.ModelAdmin):
    list_display = ('attempt', 'question', 'selected_option', 'is_correct', 'answered_at')
    list_filter = ('is_correct',)
    readonly_fields = ('answered_at',)


# Customize admin site header
admin.site.site_header = '🎯 Quiz Platform Admin'
admin.site.site_title = 'Quiz Platform'
admin.site.index_title = 'Manage Your Quiz Platform'
