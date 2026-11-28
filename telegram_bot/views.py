
import requests
from django.conf import settings
from django.db import transaction
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from fammer.models import Farmer



def send_telegram_message(chat_id, message):

    url = (
        f"https://api.telegram.org/"
        f"bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
    )

    try:
        response = requests.post(
            url,
            json={
                "chat_id": chat_id,
                "text": message
            },
            timeout=10
        )

        result = response.json()

        print("Telegram Response:", result)

        return result

    except requests.RequestException as e:
        print("Telegram Error:", str(e))

        return {
            "ok": False,
            "error": str(e)
        }


class TelegramWebhook(APIView):

    permission_classes = [AllowAny]

    def post(self, request):

        message = request.data.get("message", {})

        text = message.get("text", "").strip()
        chat_id = message.get("chat", {}).get("id")

        print("Telegram Message:", text)
        print("Telegram Chat ID:", chat_id)

        if not chat_id:
            return Response({"ok": True})

        # 1. Normal /start
        if text == "/start" or text.startswith("/start@"):

            send_telegram_message(
                chat_id,
                "🌾 សូមស្វាគមន៍មកកាន់កសិករឌីជីថល!\n\n"
                "សួស្តី! 👋\n"
                "សូមស្វាគមន៍មកកាន់សហគមន៍កសិកម្មរបស់យើងខ្ញុំ។\n\n"
                "🚜 ភ្ជាប់ហាងកសិដ្ឋានរបស់អ្នក\n"
                "📦 គ្រប់គ្រងផលិតផលកសិកម្ម\n"
                "🛒 ភ្ជាប់ជាមួយអ្នកទិញ និងអ្នកលក់\n\n"
                "ដើម្បីភ្ជាប់ហាងរបស់អ្នកជាមួយ Telegram Bot "
                "សូមចូលទៅកាន់កម្មវិធី AgriConnect របស់អ្នក "
                "ហើយចុចប៊ូតុង Connect Telegram។\n\n"
                "🌱 សូមជូនពរឱ្យការធ្វើកសិកម្មរបស់អ្នកទទួលបានជោគជ័យ!"
            )

            return Response({"ok": True})

        # 2. Connection with token
        if text.startswith("/start connect_"):

            parts = text.split(maxsplit=1)

            if len(parts) != 2:
                return Response({"ok": True})

            token = parts[1].replace("connect_", "", 1)

            try:

                with transaction.atomic():

                    store = Farmer.objects.select_for_update().get(
                        telegram_connect_token=token
                    )

                    # Check existing connection
                    if (
                        store.telegram_connected
                        and str(store.telegram_chat_id) != str(chat_id)
                    ):

                        send_telegram_message(
                            chat_id,
                            "⚠️ ហាងនេះត្រូវបានភ្ជាប់ជាមួយ Telegram គណនីផ្សេងរួចហើយ។\n\n"
                            "សូមទាក់ទងអ្នកគ្រប់គ្រង ប្រសិនបើអ្នកចង់ផ្លាស់ប្ដូរការភ្ជាប់។"
                        )

                        return Response({
                            "ok": True,
                            "message": "Store already connected"
                        })

                    # Connect Telegram
                    store.telegram_chat_id = str(chat_id)
                    store.telegram_connected = True

                    store.save(update_fields=[
                        "telegram_chat_id",
                        "telegram_connected"
                    ])

                send_telegram_message(
                    chat_id,
                    f"🎉 សូមស្វាគមន៍មកកាន់កសិករឌីជីថល!\n\n"
                    f"សួស្តី ហាង {store.farm_name}! 🌾\n\n"
                    "✅ ហាងរបស់អ្នកត្រូវបានភ្ជាប់ជាមួយ Telegram ដោយជោគជ័យ!\n\n"
                    "ចាប់ពីពេលនេះតទៅ អ្នកអាចទទួលបានការជូនដំណឹង "
                    "ពីហាងរបស់អ្នកតាមរយៈ Telegram។\n\n"
                    "🚜 សូមជូនពរឱ្យអាជីវកម្មកសិកម្មរបស់អ្នករីកចម្រើន!"
                )

                return Response({
                    "ok": True,
                    "message": "Telegram connected successfully"
                })

            except Farmer.DoesNotExist:

                send_telegram_message(
                    chat_id,
                    "❌ សូមអភ័យទោស! លេខកូដភ្ជាប់នេះមិនត្រឹមត្រូវទេ។\n\n"
                    "សូមចូលទៅកាន់កម្មវិធី AgriConnect របស់អ្នក "
                    "ដើម្បីបង្កើត Link ភ្ជាប់ថ្មីម្តងទៀត។"
                )

                return Response({"ok": True})

        return Response({"ok": True})
