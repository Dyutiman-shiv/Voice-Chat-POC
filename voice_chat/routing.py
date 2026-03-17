from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    re_path(r'ws/voice_chat/$', consumers.VoiceConversationConsumer.as_asgi()),
]