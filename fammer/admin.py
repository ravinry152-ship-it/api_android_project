from django.contrib import admin
from fammer.models import (
    Trader,Farmer,Category, FarmerTelegramBot,
    Product,PurchaseRequest,Order,OrderItem,PasswordResetOTP
)


admin.site.register(Trader)
admin.site.register(Farmer)
admin.site.register(Category)
admin.site.register(Product)
admin.site.register(PurchaseRequest)
admin.site.register(Order)
admin.site.register(OrderItem)
admin.site.register(FarmerTelegramBot)
admin.site.register(PasswordResetOTP)

