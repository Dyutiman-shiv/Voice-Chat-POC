from django.contrib import admin
from .models import TTSConfiguration

@admin.register(TTSConfiguration)
class TTSConfigurationAdmin(admin.ModelAdmin):
    list_display = ('voice_id', 'language_code', 'speaking_rate', 'pitch', 'is_active', 'updated_at')
    list_filter = ('is_active', 'voice_id', 'language_code')
    search_fields = ('voice_id', 'language_code')
    
    fieldsets = (
        (None, {
            'fields': ('voice_id', 'language_code', 'is_active')
        }),
        ('Voice Properties', {
            'fields': ('speaking_rate', 'pitch'),
        }),
    )
