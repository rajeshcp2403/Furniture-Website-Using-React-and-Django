# urls.py
from django.urls import path
from rest_framework.routers import DefaultRouter
from .views import MyCartView, CartItemViewSet

router = DefaultRouter()
router.register("cart-items", CartItemViewSet, basename="cart-item")

urlpatterns = [path("", MyCartView.as_view())] + router.urls