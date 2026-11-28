import uuid
from django.db import models
from django.contrib.auth.models import User
from django.conf import settings
from django.utils import timezone

class Trader(models.Model) :
    id = models.AutoField(primary_key =True)
    user = models.OneToOneField(User, on_delete = models.CASCADE)
    business_name = models.CharField(max_length = 200)
    contact_number = models.CharField(max_length = 30)
    address = models.TextField()
    created_at = models.DateTimeField(auto_now_add  =True)
    
    def __str__(self) :
        return self.business_name


class Farmer(models.Model) :
    id = models.AutoField(primary_key =True)
    user = models.OneToOneField(User, on_delete = models.CASCADE)
    farm_name = models.CharField(max_length = 200)
    store_name = models.CharField(max_length = 30)
    address = models.TextField()
    created_at = models.DateTimeField(auto_now_add  =True)

    telegram_connect_token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    telegram_chat_id = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    telegram_connected = models.BooleanField(default=False)

    def __str__(self) :
        return self.farm_name


class Category(models.Model) :
    id = models.AutoField(primary_key =True)
    category_name = models.CharField(max_length = 100)

    def __str__(self) :
        return self.category_name


class Product(models.Model) :
    id = models.AutoField(primary_key =True)
    product_name = models.CharField(max_length = 200)
    farmer_id = models.ForeignKey(Farmer, on_delete = models.CASCADE)
    category = models.ForeignKey(Category, on_delete = models.CASCADE)
    product_price = models.DecimalField(max_digits = 10, decimal_places = 2)
    product_description = models.TextField()
    quantity = models.IntegerField()
    product_image = models.ImageField(upload_to = 'product_images/', null = True, blank = True)
    created_at = models.DateTimeField(auto_now_add = True)

    def __str__(self) :
        return self.product_name


class  PurchaseRequest(models.Model) :
    id = models.AutoField(primary_key =True)
    trader_id = models.ForeignKey(Trader, on_delete = models.CASCADE)
    product_name = models.CharField(max_length = 200)
    quantity_needed = models.IntegerField()
    requested_at = models.DateTimeField(auto_now_add = True)
    unit = models.CharField(max_length = 400)
    target_price = models.DecimalField(max_digits = 10, decimal_places = 2)

    def __str__(self) :
        return f"Request by {self.trader_id.business_name} for {self.product_name}"

class Order(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Confirmed', 'Confirmed'),
        ('Processing', 'Processing'),
        ('Shipped', 'Shipped'),
        ('Completed', 'Completed'),
        ('Cancelled', 'Cancelled'),
    ]

    id = models.AutoField(primary_key=True)

    order_number = models.CharField(
        max_length=50,
        unique=True
    )

    # អ្នកទិញ អាចជា Farmer ឬ Trader
    buyer = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='purchases'
    )

    # អ្នកលក់
    seller = models.ForeignKey(
        Farmer,
        on_delete=models.PROTECT,
        related_name='sales'
    )

    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0.00
    )

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default='Pending'
    )

    shipping_address = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.order_number


class OrderItem(models.Model):
    id = models.AutoField(primary_key=True)

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='items'
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name='order_items'
    )

    quantity = models.PositiveIntegerField(default=1)

    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    sub_total = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    def __str__(self):
        return f"{self.product.product_name} - {self.quantity}"


class FarmerTelegramBot(models.Model):

    farmer = models.ForeignKey(
        Farmer,
        on_delete=models.CASCADE,
        related_name="telegram"
    )

    chat_id = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True
    )

    telegram_username = models.CharField(
        max_length=150,
        null=True,
        blank=True
    )

    connect_token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    is_connected = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.farmer.farm_name} - Telegram"


class PasswordResetOTP(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='password_reset_otps'
    )
    otp_hash = models.CharField(max_length=255)
    expires_at = models.DateTimeField()
    attempts = models.PositiveIntegerField(default=0)
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def is_expired(self):
        return timezone.now() > self.expires_at

    def __str__(self):
        return f"OTP for {self.user.email}"


