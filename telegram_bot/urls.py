from django.urls import path
from .views import TelegramWebhook
urlpatterns = [
    path(
        "telegram/webhook/",
        TelegramWebhook.as_view(),
        name="telegram-webhook"
    ),
]