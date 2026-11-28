from django.urls import path
from .views import(
    Login,Register,ForgotPassword,ResetPassword,
    ProductCategory,ProductView,ProductCategoryDetail,
    ProductViewDetail,MyProductView,FarmerStore,StoreDetail
)
from rest_framework_simplejwt.views import TokenRefreshView

urlpatterns = [
    path("login/", Login.as_view(), name="login"),
    path("signup/",Register.as_view(), name="signup"),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('forgot-password/',ForgotPassword.as_view(),name='forgot-password'),
    path('reset-password/',ResetPassword.as_view(),name='reset-password' ),
    path('category/',ProductCategory.as_view(), name="category"),
    path('category/<int:pk>/',ProductCategoryDetail.as_view(), name="category"),
    path('product/',ProductView.as_view(),name="product"),
    path('product/<int:pk>/',ProductViewDetail.as_view(), name='product'),
    path('my-product/', MyProductView.as_view(), name="my-product"),
    path('store/', FarmerStore.as_view()),
    path('store/<int:pk>/',StoreDetail.as_view())
    
]
