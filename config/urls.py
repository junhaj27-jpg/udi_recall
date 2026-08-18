from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include,path
from rest_framework.routers import DefaultRouter
from drf_spectacular.views import SpectacularAPIView,SpectacularSwaggerView
from apps.api import DeviceViewSet,LotViewSet,SerialViewSet,ShipmentViewSet,RecallViewSet,ActionViewSet
from apps.views import dashboard,trace_search,device_list,shipment_list,recall_list,recall_detail,download_attachment
router=DefaultRouter(); router.register("devices",DeviceViewSet); router.register("lots",LotViewSet); router.register("serials",SerialViewSet); router.register("shipments",ShipmentViewSet); router.register("recalls",RecallViewSet); router.register("actions",ActionViewSet)
urlpatterns=[path("admin/",admin.site.urls),path("accounts/login/",auth_views.LoginView.as_view(),name="login"),path("accounts/logout/",auth_views.LogoutView.as_view(),name="logout"),path("",dashboard,name="dashboard"),path("devices/",device_list,name="device-list"),path("shipments/",shipment_list,name="shipment-list"),path("trace/",trace_search,name="trace-search"),path("recalls/",recall_list,name="recall-list"),path("recalls/<int:pk>/",recall_detail,name="recall-detail"),path("attachments/<int:pk>/download/",download_attachment,name="attachment-download"),path("api/",include(router.urls)),path("api/schema/",SpectacularAPIView.as_view(),name="schema"),path("api/docs/",SpectacularSwaggerView.as_view(url_name="schema"),name="swagger-ui")]
