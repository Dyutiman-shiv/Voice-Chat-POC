from django.db import models

class TTSConfiguration(models.Model):
    """
    Voice configuration settings for the text-to-speech service.
    These settings can be modified through the Django admin interface.
    """
    voice_id = models.CharField(
        max_length=100, 
        default='alloy',
        help_text='OpenAI voice ID (e.g., alloy, echo, fable, onyx, nova, shimmer)'
    )
    language_code = models.CharField(
        max_length=2,  # Changed max_length to 2
        default='en',  # Changed default to 'en'
        help_text='Language code in ISO-639-1 format (e.g., en, fr)'
    )
    speaking_rate = models.FloatField(
        default=1.0,
        help_text='Speaking rate (0.25 to 4.0, where 1.0 is normal speed)'
    )
    pitch = models.FloatField(
        default=1.0,
        help_text='Voice pitch (-20.0 to 20.0, where 1.0 is normal pitch)'
    )
    is_active = models.BooleanField(
        default=True,
        help_text='Whether this configuration is currently active'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "TTS Configuration"
        verbose_name_plural = "TTS Configurations"
    
    def __str__(self):
        return f"{self.voice_id} ({self.language_code}) - Rate: {self.speaking_rate}, Pitch: {self.pitch}"
    
    @classmethod
    def get_active_config(cls):
        """
        Returns the most recently updated active configuration.
        
        Note: When called from an async context, use database_sync_to_async decorator.
        """
        return cls.objects.filter(is_active=True).order_by('-updated_at').first()

    def transcribe(self, language_code):
        # Ensure language code is in ISO-639-1 format (2 letters)
        language_code = language_code[:2].lower() if language_code else 'en'
