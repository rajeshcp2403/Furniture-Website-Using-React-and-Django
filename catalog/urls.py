from rest_framework.routers import DefaultRouter

from .views import CategoryViewSet, ProductReviewViewSet, ProductViewSet

router = DefaultRouter()
router.register("categories", CategoryViewSet, basename="category")
router.register("products", ProductViewSet, basename="product")
router.register("reviews", ProductReviewViewSet, basename="review")

urlpatterns = router.urls
