from .models import FarmerTelegramBot
from .services import send_telegram_message


def notify_new_order(order):

    try:
        telegram = FarmerTelegramBot.objects.get(
            farmer=order.seller,
            is_connected=True
        )

    except FarmerTelegramBot.DoesNotExist:
        return False

    buyer_name = order.buyer.username

    message = (
        "🛒 <b>NEW ORDER!</b>\n\n"
        f"Order: {order.order_number}\n"
        f"Customer: {buyer_name}\n"
        f"Total: ${order.total_amount}\n"
        f"Status: {order.status}\n\n"
        "<b>Order Items:</b>\n"
    )

    for item in order.items.select_related("product"):
        message += (
            f"\n• {item.product.product_name}\n"
            f"  Quantity: {item.quantity}\n"
            f"  Subtotal: ${item.sub_total}\n"
        )

    message += "\nPlease check your order."

    keyboard = {
        "inline_keyboard": [
            [
                {
                    "text": "✅ Confirm Order",
                    "callback_data": f"confirm_{order.id}"
                },
                {
                    "text": "❌ Cancel Order",
                    "callback_data": f"cancel_{order.id}"
                }
            ]
        ]
    }

    return send_telegram_message(
        telegram.chat_id,
        message,
        keyboard
    )