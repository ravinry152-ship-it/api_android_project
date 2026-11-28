from rest_framework import serializers
from .models import (
    Category,Product,Farmer
)


class CategorySerializer(serializers.ModelSerializer) :
    class Meta :
        fields = "__all__"
        model = Category
        

class ProductSerializer(serializers.ModelSerializer) :
    class Meta :
        fields = "__all__"
        model = Product
        read_only_fields = ["user"]


class FarmerSerializer(serializers.ModelSerializer) :
    class Meta :
        fields = "__all__"
        model = Farmer