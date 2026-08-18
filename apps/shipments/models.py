from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError
from apps.devices.models import DeviceIdentifier, ProductionLot, SerialNumber
from apps.organizations.models import CustomerOrganization
class Shipment(models.Model):
    shipment_number=models.CharField(max_length=80,unique=True); organization=models.ForeignKey(CustomerOrganization,on_delete=models.PROTECT,related_name="shipments"); shipped_at=models.DateField(); created_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="shipments_created")
    def __str__(self): return self.shipment_number
class ShipmentItem(models.Model):
    shipment=models.ForeignKey(Shipment,on_delete=models.CASCADE,related_name="items"); device_identifier=models.ForeignKey(DeviceIdentifier,on_delete=models.PROTECT); lot=models.ForeignKey(ProductionLot,on_delete=models.PROTECT); serial=models.ForeignKey(SerialNumber,on_delete=models.PROTECT,null=True,blank=True); quantity=models.PositiveIntegerField()
    class Meta: constraints=[models.UniqueConstraint(fields=["shipment","lot","serial"],name="uq_shipment_lot_serial")]
    def clean(self):
        errors={}
        if self.lot_id and self.device_identifier_id and self.lot.device_id != self.device_identifier.device_id: errors["lot"]="UDI와 LOT의 제품이 다릅니다."
        if self.serial_id and self.serial.lot_id != self.lot_id: errors["serial"]="시리얼 번호가 LOT에 속하지 않습니다."
        if self.serial_id and self.quantity != 1: errors["quantity"]="시리얼 제품 수량은 1이어야 합니다."
        if errors: raise ValidationError(errors)
