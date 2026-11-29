from pathlib import Path
import mimetypes
import time
import requests
from django.apps import apps
from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from fammer.models import Farmer

BASE_DIR = Path(__file__).resolve().parent
VOICE_CLIPS_DIR = BASE_DIR / "voice_clips"

# ការពារកុំឱ្យផ្ញើ auto-reply ស្ទួនទៅ chat_id ដដែលក្នុងរយៈពេល 3 វិនាទី
AUTO_REPLY_COOLDOWN_SECONDS = 3


def send_telegram_message(chat_id, message):
    url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"

    try:
        response = requests.post(
            url,
            json={
                "chat_id": chat_id,
                "text": message,
            },
            timeout=10,
        )

        result = response.json()
        print("Telegram Response:", result)
        return result

    except requests.RequestException as e:
        print("Telegram Error:", str(e))
        return {
            "ok": False,
            "error": str(e),
        }



def send_telegram_voice(
    chat_id,
    audio_bytes: bytes,
    filename: str = "reply.ogg",
    caption: str = None,
):
    url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendVoice"

    payload = {"chat_id": chat_id}

    if caption:
        payload["caption"] = caption[:1024]

    try:
        response = requests.post(
            url,
            data=payload,
            files={
                "voice": (
                    "reply.ogg",
                    audio_bytes,
                    "audio/ogg"
                )
            },
            timeout=30,
        )

        result = response.json()

        print("TELEGRAM VOICE STATUS:", response.status_code)
        print("TELEGRAM VOICE RESPONSE:", result)

        return result

    except requests.RequestException as e:
        print("TELEGRAM VOICE ERROR:", repr(e))
        return {"ok": False, "error": str(e)}



def synthesize_owner_voice(text: str, store=None) -> bytes | None:
    """
    Generate Khmer speech using Kiri TTS.
    Return OGG/OPUS audio bytes for Telegram voice message.
    """

    if not text or not text.strip():
        print("KIRI ERROR: Empty text")
        return None

    api_url = getattr(
        settings,
        "VOICE_CLONE_API_URL",
        "https://api.kiritts.com/v1/audio/speech"
    )

    api_key = getattr(settings, "VOICE_CLONE_API_KEY", None)

    # IMPORTANT:
    # voice_profile_id must contain the actual voice NAME
    # returned by GET https://api.kiritts.com/v1/voices
    voice_name = (
        getattr(store, "voice_profile_id", None)
        if store else None
    ) or getattr(settings, "KIRI_DEFAULT_VOICE", "Maly")

    enable_voice = (
        getattr(store, "enable_voice_reply", True)
        if store else True
    )

    if not enable_voice:
        print("KIRI ERROR: Voice reply disabled for this store")
        return None

    if not api_key:
        print("KIRI ERROR: VOICE_CLONE_API_KEY is missing")
        return None

    print("KIRI: Generating audio...")
    print("KIRI Voice:", voice_name)
    print("KIRI Text length:", len(text))

    try:
        response = requests.post(
            api_url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": "kiritts",
                "input": text[:4096],
                "voice": voice_name,
                "response_format": "opus",
            },
            timeout=60,
        )

        print("KIRI STATUS:", response.status_code)
        print("KIRI CONTENT TYPE:", response.headers.get("Content-Type"))
        print("KIRI AUDIO SIZE:", len(response.content))

        if response.status_code != 200:
            print("KIRI API ERROR:", response.text[:1000])
            return None

        if not response.content:
            print("KIRI ERROR: Empty audio response")
            return None

        content_type = response.headers.get("Content-Type", "").lower()

        if "json" in content_type:
            print("KIRI ERROR: API returned JSON instead of audio")
            print(response.text[:1000])
            return None

        print("KIRI SUCCESS: Audio generated")
        return response.content

    except requests.RequestException as e:
        print("KIRI REQUEST ERROR:", repr(e))
        return None

    except Exception as e:
        print("KIRI UNKNOWN ERROR:", repr(e))
        return None




def get_prerecorded_voice_bytes(
    reply_text: str,
    user_text: str = ""
) -> tuple[bytes | None, str]:

    clean = (user_text or "").strip().lower()

    if any(k in clean for k in [
    "តម្លៃ", "ថ្លៃ", "ប៉ុន្មាន", "price",
    "ថ្លៃប៉ុន្មាន", "តម្លៃប៉ុន្មាន",
    "លក់ប៉ុន្មាន", "មួយប៉ុន្មាន"
   ]):
     candidates = [
        "price.ogg",
        "price.mp3",
        "default.ogg"
    ]

    elif any(k in clean for k in [
    "មានទំនិញអ្វីខ្លះ",
    "ទំនិញមានអ្វី",
    "មានអីលក់",
    "មានលក់អ្វី",
    "ផលិតផល",
    "product",
    "products"
  ]):
     candidates = [
        "product.ogg",
        "default.ogg"
    ]

    elif any(k in clean for k in [
    "ដឹកជញ្ជូន", "ដឹក", "delivery",
    "ផ្ញើទំនិញ", "មកដល់", "ដឹកឥវ៉ាន់"
   ]):
     candidates = [
        "delivery.ogg",
        "default.ogg"
    ]

    elif any(k in clean for k in [
        "ជំនួយ", "help", "មុខងារ"
    ]):
        candidates = [
            "audio_2.ogg",
            "default.ogg"
        ]

    else:
        candidates = [
            "audio_2.ogg",
            "default.mp3"
        ]

    for name in candidates:
        clip_path = VOICE_CLIPS_DIR / name

        if clip_path.exists() and clip_path.is_file():
            data = clip_path.read_bytes()

            if data:
                return data, name

    return None, "reply.ogg"


def _get_product_model():
    """ស្វែងរក Product model ក្នុង app `fammer` ដោយសុវត្ថិភាព"""
    for model_name in ("Product", "Produce", "Item"):
        try:
            return apps.get_model("fammer", model_name)
        except LookupError:
            continue
    return None


def _format_price_reply(text: str, user_name: str = "", store=None) -> str:
    """ទាញតម្លៃផលិតផលពី database (តាមហាងបើមាន ឬទាំងអស់) ពេលមានអ្នកសួរតម្លៃ"""
    greeting_name = f" {user_name}" if user_name else ""
    store_label = f" (ហាង {store.farm_name})" if store and getattr(store, "farm_name", None) else ""

    ProductModel = _get_product_model()
    if not ProductModel:
        return (
            f"សួស្តី{greeting_name}{store_label}! 🌱\n"
            "សម្រាប់ព័ត៌មានតម្លៃផលិតផលកសិកម្ម សូមបញ្ជាក់ឈ្មោះផលិតផល ឬបរិមាណ "
            "ដើម្បីខ្ញុំពិនិត្យ និងជូនដំណឹងបន្ថែមជូន។"
        )

    qs = ProductModel.objects.all()

    if store is not None:
        field_names = {f.name for f in ProductModel._meta.get_fields()}
        if "store" in field_names:
            store_qs = qs.filter(store=store)
            if store_qs.exists():
                qs = store_qs
        elif "farmer" in field_names:
            farmer_qs = qs.filter(farmer=store)
            if farmer_qs.exists():
                qs = farmer_qs

    products = list(qs[:20])
    if not products:
        return (
            f"សួស្តី{greeting_name}{store_label}! 🌱\n"
            "បច្ចុប្បន្នមិនទាន់មានបញ្ជីតម្លៃផលិតផលក្នុងប្រព័ន្ធនៅឡើយទេ។"
        )

    clean_query = (text or "").lower()
    matched = []
    all_formatted = []

    for p in products:
        name = (
            getattr(p, "name", None)
            or getattr(p, "title", None)
            or getattr(p, "product_name", None)
            or str(p)
        )
        price = getattr(p, "price", None)
        unit = getattr(p, "unit", None) or "គីឡូក្រាម"

        price_str = "សូមសាកសួរផ្ទាល់" if price is None else f"{price} / {unit}"
        line = f"• {name}: {price_str}"
        all_formatted.append(line)

        if name and name.lower() in clean_query:
            matched.append(line)

    items_to_show = matched if matched else all_formatted[:8]
    header = (
        f"សួស្តី{greeting_name}{store_label}! 🌱\n"
        "នេះជាតម្លៃផលិតផលកសិកម្ម៖\n\n"
    )
    return header + "\n".join(items_to_show)


def build_auto_reply(text: str, user_name: str = "", store=None) -> str:
    """បង្កើតសារតបស្វ័យប្រវត្តិសម្រាប់សារទូទៅរបស់អ្នកប្រើ"""
    clean = (text or "").strip().lower()
    greeting_name = f" {user_name}" if user_name else ""
    store_label = f" (ហាង {store.farm_name})" if store and getattr(store, "farm_name", None) else ""

    if not clean:
        return (
            f"សួស្តី{greeting_name}! ខ្ញុំបានទទួលសាររបស់អ្នកហើយ។\n"
            "សូមវាយសំណួរ ឬប្រាប់ពីតម្រូវការរបស់អ្នក ដើម្បីឱ្យប្រព័ន្ធជួយសម្របសម្រួលជូន។"
        )

    if any(k in clean for k in ["តម្លៃ", "price", "ថ្លៃប៉ុន្មាន", "ប៉ុន្មាន"]):
        return _format_price_reply(text, user_name=user_name, store=store)

    if any(k in clean for k in ["ភ្ជាប់", "connect", "link", "token"]):
        return (
            f"សួស្តី{greeting_name}! 🚜\n"
            "ដើម្បីភ្ជាប់ហាងរបស់អ្នក សូមចូលទៅកាន់កម្មវិធី AgriConnect "
            "ហើយចុចប៊ូតុង Connect Telegram។"
        )

    if any(k in clean for k in ["ជំនួយ", "help", "មុខងារ", "menu"]):
        return (
            f"សួស្តី{greeting_name}! 📋\n"
            "ពាក្យបញ្ជាដែលអាចប្រើបាន៖\n"
            "• /start — សារស្វាគមន៍\n"
            "• /start connect_<token> — ភ្ជាប់ហាងជាមួយ Telegram\n"
            "• ឬផ្ញើសារសួរអំពីផលិតផល / ការភ្ជាប់ហាង"
        )

    return (
        f"សួស្តី{greeting_name}{store_label}! 🙏\n"
        f"ប្រព័ន្ធបានទទួលសាររបស់អ្នក៖ «{text}»\n"
        "យើងនឹងពិនិត្យ និងឆ្លើយតបជូនឆាប់ៗនេះ។"
    )


def _should_skip_duplicate_reply(chat_id, text: str) -> bool:
    """រំលងបើមានការផ្ញើ auto-reply ទៅ chat_id ដដែលជាមួយសារដដែលក្នុងរយៈពេល 3 វិនាទី"""
    key = f"tg_last_reply_{chat_id}"
    now = time.monotonic()
    prev = cache.get(key)
    if prev and (now - prev.get("ts", 0)) < AUTO_REPLY_COOLDOWN_SECONDS and prev.get("text") == text:
        return True
    cache.set(key, {"ts": now, "text": text}, timeout=30)
    return False



def send_auto_reply(
    chat_id,
    reply_text: str,
    store=None,
    user_text: str = "",
    send_text_along_with_voice: bool = False,
):
    if _should_skip_duplicate_reply(
        chat_id,
        user_text or reply_text
    ):
        return

    # 1. Try Kiri TTS
    audio_bytes = synthesize_owner_voice(
        reply_text,
        store=store
    )

    filename = "reply.ogg"

    # 2. Fallback to prerecorded audio
    if not audio_bytes:
        audio_bytes, filename = get_prerecorded_voice_bytes(
            reply_text,
            user_text=user_text
        )

    # 3. Send voice
    if audio_bytes:
        voice_res = send_telegram_voice(
            chat_id,
            audio_bytes,
            filename=filename
        )

        if voice_res and voice_res.get("ok"):
            if send_text_along_with_voice:
                send_telegram_message(chat_id, reply_text)
            return

        print("VOICE SEND FAILED:", voice_res)

    # 4. Fallback to text
    send_telegram_message(chat_id, reply_text)



class TelegramWebhook(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        data = request.data or {}

        update_id = data.get("update_id")
        if update_id is not None:
            cache_key = f"tg_webhook_update_{update_id}"
            if cache.get(cache_key):
                return Response({"ok": True})
            cache.set(cache_key, True, timeout=300)

        message = data.get("message") or data.get("edited_message") or {}

        from_user = message.get("from", {})
        if from_user.get("is_bot"):
            return Response({"ok": True})

        text = (message.get("text") or "").strip()
        chat_id = message.get("chat", {}).get("id")

        print("Telegram Message:", text)
        print("Telegram Chat ID:", chat_id)

        if not chat_id:
            return Response({"ok": True})

        # 1. Connection with token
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

                    if (
                        store.telegram_connected
                        and str(store.telegram_chat_id) != str(chat_id)
                    ):
                        send_telegram_message(
                            chat_id,
                            "⚠️ ហាងនេះត្រូវបានភ្ជាប់ជាមួយ Telegram គណនីផ្សេងរួចហើយ។\n\n"
                            "សូមទាក់ទងអ្នកគ្រប់គ្រង ប្រសិនបើអ្នកចង់ផ្លាស់ប្ដូរការភ្ជាប់។",
                        )
                        return Response({
                            "ok": True,
                            "message": "Store already connected",
                        })

                    store.telegram_chat_id = str(chat_id)
                    store.telegram_connected = True
                    store.save(update_fields=[
                        "telegram_chat_id",
                        "telegram_connected",
                    ])

                send_telegram_message(
                    chat_id,
                    f"🎉 សូមស្វាគមន៍មកកាន់កសិករឌីជីថល!\n\n"
                    f"សួស្តី ហាង {store.farm_name}! 🌾\n\n"
                    "✅ ហាងរបស់អ្នកត្រូវបានភ្ជាប់ជាមួយ Telegram ដោយជោគជ័យ!\n\n"
                    "ចាប់ពីពេលនេះតទៅ អ្នកអាចទទួលបានការជូនដំណឹង "
                    "ពីហាងរបស់អ្នកតាមរយៈ Telegram។\n\n"
                    "🚜 សូមជូនពរឱ្យអាជីវកម្មកសិកម្មរបស់អ្នករីកចម្រើន!",
                )

                return Response({
                    "ok": True,
                    "message": "Telegram connected successfully",
                })

            except Farmer.DoesNotExist:
                send_telegram_message(
                    chat_id,
                    "❌ សូមអភ័យទោស! លេខកូដភ្ជាប់នេះមិនត្រឹមត្រូវទេ។\n\n"
                    "សូមចូលទៅកាន់កម្មវិធី AgriConnect របស់អ្នក "
                    "ដើម្បីបង្កើត Link ភ្ជាប់ថ្មីម្តងទៀត។",
                )
                return Response({"ok": True})

        # 2. Normal /start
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
                "🌱 សូមជូនពរឱ្យការធ្វើកសិកម្មរបស់អ្នកទទួលបានជោគជ័យ!",
            )
            return Response({"ok": True})

        # 3. Auto voice reply (1 voice per message)
        user_name = from_user.get("first_name") or from_user.get("username") or ""
        connected_store = Farmer.objects.filter(telegram_chat_id=str(chat_id)).first()
        reply_text = build_auto_reply(text, user_name=user_name, store=connected_store)

        send_auto_reply(
            chat_id=chat_id,
            reply_text=reply_text,
            store=connected_store,
            user_text=text,
            send_text_along_with_voice=False,
        )

        return Response({"ok": True})