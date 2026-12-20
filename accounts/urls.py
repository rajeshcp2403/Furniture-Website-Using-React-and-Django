from rest_framework.routers import DefaultRouter
from .views import RegisterViewSet, LoginViewSet, UserViewSet

router = DefaultRouter()
router.register("register", RegisterViewSet, basename="register")
router.register("login", LoginViewSet, basename="login")
router.register("users", UserViewSet, basename="users")

urlpatterns = router.urls