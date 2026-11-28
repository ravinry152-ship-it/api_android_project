import hashlib
import secrets
import logging
from datetime import timedelta
from django.contrib.auth.hashers import make_password, check_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.utils import timezone
from rest_framework.views import APIView  
from rest_framework.response import Response
from rest_framework import  status
from rest_framework.permissions import AllowAny, IsAuthenticatedOrReadOnly, IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth.models import User
from.models import(
    PasswordResetOTP
)
from django.conf import settings
from django.core.cache import cache
from .models import(
    Category,Product,Farmer
)

from .serializer import(
    CategorySerializer,ProductSerializer,FarmerSerializer
)



class Register(APIView) :
    authentication_classes = []
    def post(self , request , format =None) :
        try :
            username = request.data.get('username')
            email = request.data.get('email')
            password = request.data.get('password')
            if not email or not password or not username :
                return Response({
                    'error': "Username, email, and password are required"
                }, status=status.HTTP_400_BAD_REQUEST)
            if User.objects.filter(username=username).exists():
                return Response({'error': 'គណនីនេះត្រូវបានចុះឈ្មោះរួចហេីយ'}, status=status.HTTP_400_BAD_REQUEST)
            if User.objects.filter(email=email).exists():
                return Response({'error': 'គណនីនេះធ្លាប់បានចុះឈ្មោះរួចហេីយ'}, status=status.HTTP_400_BAD_REQUEST)
            user = User.objects.create_user(username=username, email=email, password=password)
            refresh = RefreshToken.for_user(user)
            return Response({
                'refresh': str(refresh),
                'access': str(refresh.access_token),
            }, status=status.HTTP_201_CREATED)
        except Exception as e :
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
#====================================Login_api======================================


class Login(APIView) :
    authentication_classes = []
    def post(self , request , format=None) :
        email = request.data.get('email')
        password = request.data.get('password')
        
        # កែប្រែលក្ខខណ្ឌឆែកត្រឹមតែ email និង password
        if not email or not password :
            return Response({
                'error': "សូមបញ្ចូល Email និងលេខសម្ងាត់ឱ្យបានត្រឹមត្រូវ"   
            }, status=status.HTTP_400_BAD_REQUEST)
            
        try :
            user_obj = User.objects.get(email=email)
            username = user_obj.username 
        except User.DoesNotExist :
            return Response({
                'error': "មិនមានគណនីប្រើប្រាស់អ៊ីម៉ែលនេះទេ"
            }, status=status.HTTP_404_NOT_FOUND)
            
        if user_obj is not None :
            if user_obj.check_password(password):
                refresh = RefreshToken.for_user(user_obj)
                return Response({
                    'refresh': str(refresh),
                    'access': str(refresh.access_token),
                    'username': username
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    'error': "ពាក្យសម្ងាត់មិនត្រឹមត្រូវទេ"
                }, status=status.HTTP_400_BAD_REQUEST)


class ForgotPassword(APIView):

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):

        email = request.data.get('email', '').strip().lower()

        if not email:
            return Response({
                'error': 'សូមបញ្ចូល Email'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            # Avoid revealing whether an account exists
            return Response({
                'message': 'បើ Email មានក្នុងប្រព័ន្ធ OTP នឹងត្រូវបានផ្ញើទៅ Email របស់អ្នក'
            }, status=status.HTTP_200_OK)

        # Invalidate previous OTPs
        PasswordResetOTP.objects.filter(
            user=user,
            is_used=False
        ).update(is_used=True)

        # Generate 6-digit OTP
        otp = str(secrets.randbelow(900000) + 100000)

        # Save hashed OTP (valid for 5 minutes)
        PasswordResetOTP.objects.create(
            user=user,
            otp_hash=make_password(otp),
            expires_at=timezone.now() + timedelta(minutes=5)
        )

        # Send OTP to Email
        try:
            send_mail(
                subject='Password Reset OTP',
                message=f'''
Hello {user.username},

Your OTP code is: {otp}

This OTP will expire in 5 minutes.

If you did not request a password reset,
please ignore this email.
                ''',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=False
            )

        except Exception:
            # Invalidate OTP if email sending fails
            PasswordResetOTP.objects.filter(
                user=user,
                is_used=False
            ).update(is_used=True)

            return Response({
                'error': 'មិនអាចផ្ញើ OTP បានទេ សូមព្យាយាមម្ដងទៀត'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response({
            'message': 'OTP ត្រូវបានផ្ញើទៅ Email របស់អ្នកហើយ',
            'expires_in': 300
        }, status=status.HTTP_200_OK)


# ==================================
# 2. VERIFY OTP + RESET PASSWORD
# ==================================

class ResetPassword(APIView):

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):

        email = request.data.get('email', '').strip().lower()
        otp = request.data.get('otp', '').strip()
        new_password = request.data.get('new_password')

        if not email or not otp or not new_password:
            return Response({
                'error': 'សូមបញ្ចូល Email, OTP និង Password ថ្មី'
            }, status=status.HTTP_400_BAD_REQUEST)

        if not otp.isdigit() or len(otp) != 6:
            return Response({
                'error': 'OTP ត្រូវមាន 6 ខ្ទង់'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            return Response({
                'error': 'OTP ឬ Email មិនត្រឹមត្រូវទេ'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Get latest unused OTP
        otp_obj = PasswordResetOTP.objects.filter(
            user=user,
            is_used=False
        ).order_by('-created_at').first()

        if otp_obj is None:
            return Response({
                'error': 'OTP មិនត្រឹមត្រូវ ឬផុតកំណត់'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Check expiration
        if otp_obj.is_expired():
            otp_obj.is_used = True
            otp_obj.save(update_fields=['is_used'])

            return Response({
                'error': 'OTP បានផុតកំណត់ សូមស្នើសុំ OTP ថ្មី'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Limit OTP attempts
        if otp_obj.attempts >= 5:
            otp_obj.is_used = True
            otp_obj.save(update_fields=['is_used'])

            return Response({
                'error': 'អ្នកបានបញ្ចូល OTP ខុសច្រើនដង សូមស្នើសុំ OTP ថ្មី'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Verify OTP
        if not check_password(otp, otp_obj.otp_hash):
            otp_obj.attempts += 1
            otp_obj.save(update_fields=['attempts'])

            return Response({
                'error': 'OTP មិនត្រឹមត្រូវទេ'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Validate new password
        try:
            validate_password(new_password, user=user)
        except ValidationError as e:
            return Response({
                'error': list(e.messages)
            }, status=status.HTTP_400_BAD_REQUEST)

        # Update password
        user.set_password(new_password)
        user.save(update_fields=['password'])

        # Mark OTP as used
        otp_obj.is_used = True
        otp_obj.save(update_fields=['is_used'])

        # Invalidate all other OTPs
        PasswordResetOTP.objects.filter(
            user=user,
            is_used=False
        ).update(is_used=True)

        return Response({
            'message': 'ប្តូរលេខសម្ងាត់បានជោគជ័យ។ សូម Login ម្តងទៀត'
        }, status=status.HTTP_200_OK)
#===============================Category================================

class ProductCategory(APIView) :
    permission_classes = [IsAuthenticated]
    def get(self, request):
        cache_key = "category_List"
        category_cache = cache.get(cache_key)
        if category_cache is not None:
            print("Load Data from Cache")
            return Response(category_cache, status=status.HTTP_200_OK)

        else :
            print("Load data from DB")
            category = Category.objects.all()
            serializer = CategorySerializer(category, many=True)
            cache.set(cache_key, serializer.data, timeout=900)
            return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request) :
        serializer = CategorySerializer(data= request.data)
        if serializer.is_valid():
            serializer.save()
            cache.delete("category_List")
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        print(serializer.errors)
        return Response(serializer.errors,status=status.HTTP_400_BAD_REQUEST)

class ProductCategoryDetail(APIView) :
    permission_classes = [IsAuthenticated]

    def get_object(self, request, pk) :
        try :
            return Category.objects.get(pk=pk)
        except Category.DoesNotExist :
           return None

    def get(self, request,pk) :
        category = self.get_object(request, pk)
        if category is None :
            return Response({
                "error": "Category not found"
            }, status=status.HTTP_404_NOT_FOUND)
        serializer = CategorySerializer(category)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def put(self, request,pk) :
        category = self.get_object(request,pk)
        if category is None :
            return Response({
                "error": "Category not found"
            }, status=status.HTTP_404_NOT_FOUND)
        serializer = CategorySerializer(category, data=request.data)
        if serializer.is_valid() :
            serializer.save(user= request.user)
            cache.delete("category_List")
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk) :
        category = self.get_object(request,pk)
        if category is None :
            return Response({
                "error": "Category not found"
            }, status=status.HTTP_404_NOT_FOUND)
        category.delete()
        cache.delete("category_List")
        return Response({
            "message": "Category deleted successfully"
        }, status=status.HTTP_200_OK)

#=======================Product==================================

class ProductView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        cache_key = "product_cache"
        product_cache = cache.get(cache_key)

        if product_cache is not None:
            return Response(
                product_cache,
                status=status.HTTP_200_OK
            )

        products = Product.objects.all().order_by("-id")
        serializer = ProductSerializer(products, many=True)

        cache.set(cache_key, serializer.data, timeout=900)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK
        )

    def post(self, request):
        serializer = ProductSerializer(data=request.data)

        if serializer.is_valid():
            # កំណត់ User ដែលបាន Login ជាម្ចាស់ Product
            serializer.save(user=request.user)

            cache.delete("product_cache")

            return Response(
                serializer.data,
                status=status.HTTP_201_CREATED
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )


class ProductViewDetail(APIView):

    permission_classes = [IsAuthenticated]

    def get_object(self, pk):
        try:
            return Product.objects.get(pk=pk)
        except Product.DoesNotExist:
            return None

    def get(self, request, pk):
        product = self.get_object(pk)

        if product is None:
            return Response(
                {"error": "Product not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = ProductSerializer(product)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK
        )

    def put(self, request, pk):
        product = self.get_object(pk)

        if product is None:
            return Response(
                {"error": "Product not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        # Check Product Owner
        if product.user != request.user:
            return Response(
                {"error": "You do not have permission to update this product."},
                status=status.HTTP_403_FORBIDDEN
            )

        serializer = ProductSerializer(
            product,
            data=request.data
        )

        if serializer.is_valid():
            serializer.save()
            cache.delete("product_cache")

            return Response(
                serializer.data,
                status=status.HTTP_200_OK
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    def delete(self, request, pk):
        product = self.get_object(pk)

        if product is None:
            return Response(
                {"error": "Product not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        # Check Product Owner
        if product.user != request.user:
            return Response(
                {"error": "You do not have permission to delete this product."},
                status=status.HTTP_403_FORBIDDEN
            )

        product.delete()
        cache.delete("product_cache")

        return Response(
            {"message": "Product deleted successfully"},
            status=status.HTTP_200_OK
        )



#====================user histrory view=============================

class MyProductView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        # Get only products created by current user
        products = Product.objects.filter(
            user=request.user
        ).order_by("-id")

        serializer = ProductSerializer(
            products,
            many=True
        )

        return Response(
            serializer.data,
            status=status.HTTP_200_OK
        )

class FarmerStore(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        cache_key = f"farmer_store_{request.user.id}"

        category_cache = cache.get(cache_key)

        if category_cache is not None:
            print("Load Data from Cache")

            return Response(
                category_cache,
                status=status.HTTP_200_OK
            )

        print("Load Data from DB")

        store = Farmer.objects.filter(user=request.user)

        serializer = FarmerSerializer(store, many=True)

        cache.set(cache_key, serializer.data, timeout=900)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK
        )

    def post(self, request):

        serializer = FarmerSerializer(data=request.data)

        if serializer.is_valid():

            # Create Store
            store = serializer.save(user=request.user)

            # Clear User Cache
            cache.delete(f"farmer_store_{request.user.id}")

            # Generate Telegram Link
            telegram_link = (
                f"https://t.me/{settings.TELEGRAM_BOT_USERNAME}"
                f"?start=connect_{store.telegram_connect_token.hex}"
            )

            return Response({

                "message": "Store created successfully",

                "store": FarmerSerializer(store).data,

                "telegram": {
                    "connected": False,
                    "bot_link": telegram_link,
                    "message": "Connect your Telegram account"
                }

            }, status=status.HTTP_201_CREATED)

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

class StoreDetail(APIView):

    permission_classes = [IsAuthenticated]

    def get_object(self, pk):
        try:
            return Farmer.objects.get(pk=pk)
        except Farmer.DoesNotExist:
            return None

    def get(self, request, pk):
        store = self.get_object(pk)

        if store is None:
            return Response(
                {"error": "Product not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = FarmerSerializer(store)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK
        )

    def put(self, request, pk):
        store = self.get_object(pk)

        if store is None:
            return Response(
                {"error": "Product not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        # Check Store Owner
        if store.user != request.user:
            return Response(
                {"error": "You do not have permission to update this product."},
                status=status.HTTP_403_FORBIDDEN
            )

        serializer = ProductSerializer(
            store,
            data=request.data
        )

        if serializer.is_valid():
            serializer.save()
            cache.delete("farmer_store")

            return Response(
                serializer.data,
                status=status.HTTP_200_OK
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    def delete(self, request, pk):
        store = self.get_object(pk)

        if store is None:
            return Response(
                {"error": "Product not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        # Check Product Owner
        if store.user != request.user:
            return Response(
                {"error": "You do not have permission to delete this product."},
                status=status.HTTP_403_FORBIDDEN
            )

        store.delete()
        cache.delete("farmer_store")

        return Response(
            {"message": "Product deleted successfully"},
            status=status.HTTP_200_OK
        )








           
        





    
