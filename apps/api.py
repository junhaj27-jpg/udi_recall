from rest_framework import serializers, viewsets
from rest_framework.permissions import BasePermission
from apps.devices.models import MedicalDevice, ProductionLot, SerialNumber
from apps.shipments.models import Shipment, ShipmentItem
from apps.recalls.models import Recall, RecallAction

class RolePermission(BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated: return False
        if request.method in ("GET", "HEAD", "OPTIONS"): return True
        if view.basename == "recall": return request.user.role in {"RA_QA", "ADMIN"}
        if view.basename == "action": return request.user.role in {"STAFF", "RA_QA", "ADMIN"}
        return request.user.role in {"RA_QA", "ADMIN"}
class DeviceSerializer(serializers.ModelSerializer):
    class Meta: model=MedicalDevice; fields="__all__"
class LotSerializer(serializers.ModelSerializer):
    class Meta: model=ProductionLot; fields="__all__"
class SerialSerializer(serializers.ModelSerializer):
    class Meta: model=SerialNumber; fields="__all__"
class ShipmentItemSerializer(serializers.ModelSerializer):
    class Meta: model=ShipmentItem; fields="__all__"
class ShipmentSerializer(serializers.ModelSerializer):
    items=ShipmentItemSerializer(many=True,read_only=True)
    class Meta: model=Shipment; fields="__all__"; read_only_fields=("created_by",)
class RecallSerializer(serializers.ModelSerializer):
    expected_quantity=serializers.IntegerField(read_only=True); recovered_quantity=serializers.IntegerField(read_only=True); unrecovered_quantity=serializers.IntegerField(read_only=True)
    class Meta: model=Recall; fields="__all__"; read_only_fields=("created_by","status","version")
class ActionSerializer(serializers.ModelSerializer):
    def validate(self,attrs):
        obj=RecallAction(**attrs); obj.full_clean(); return attrs
    class Meta: model=RecallAction; fields="__all__"
class BaseViewSet(viewsets.ModelViewSet): permission_classes=[RolePermission]
class DeviceViewSet(BaseViewSet):
    queryset=MedicalDevice.objects.select_related("manufacturer").order_by("pk"); serializer_class=DeviceSerializer; search_fields=["name","model_name","item_code","identifiers__udi_di"]; filterset_fields=["status","manufacturer"]; ordering_fields=["name","model_name"]
class LotViewSet(BaseViewSet):
    queryset=ProductionLot.objects.select_related("device").order_by("pk"); serializer_class=LotSerializer; search_fields=["lot_number","device__name"]; filterset_fields=["device","manufactured_at"]; ordering_fields=["manufactured_at","expires_at"]
class SerialViewSet(BaseViewSet):
    queryset=SerialNumber.objects.select_related("lot").order_by("pk"); serializer_class=SerialSerializer; search_fields=["serial_number","lot__lot_number"]
class ShipmentViewSet(BaseViewSet):
    queryset=Shipment.objects.select_related("organization","created_by").prefetch_related("items").order_by("pk"); serializer_class=ShipmentSerializer; search_fields=["shipment_number","organization__name","items__lot__lot_number","items__serial__serial_number","items__device_identifier__udi_di"]; filterset_fields=["organization","shipped_at"]; ordering_fields=["shipped_at"]
    def perform_create(self,s): s.save(created_by=self.request.user)
class RecallViewSet(BaseViewSet):
    queryset=Recall.objects.select_related("created_by").order_by("pk"); serializer_class=RecallSerializer; search_fields=["title","reason"]; filterset_fields=["status","risk_class"]; ordering_fields=["created_at","due_date"]
    def perform_create(self,s): s.save(created_by=self.request.user)
class ActionViewSet(BaseViewSet):
    queryset=RecallAction.objects.select_related("target","assignee").order_by("pk"); serializer_class=ActionSerializer; filterset_fields=["outcome","target__recall","target__organization"]
