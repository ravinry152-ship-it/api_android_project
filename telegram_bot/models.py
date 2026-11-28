# import uuid
# from django.db import models

# class Storebot(models.Model):
#     # Existing fields ...

#     telegram_connect_token = models.UUIDField(
#         default=uuid.uuid4,
#         unique=True,
#         editable=False
#     )

#     telegram_chat_id = models.CharField(
#         max_length=100,
#         blank=True,
#         null=True
#     )

#     telegram_connected = models.BooleanField(default=False)