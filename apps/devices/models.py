from django.db import models
from django.core.exceptions import ValidationError

class Manufacturer(models.Model):
    name=models.CharField(max_length=200,unique=True); country=models.CharField(max_length=100,blank=True)
    def __str__(self): return self.name
class MedicalDevice(models.Model):
    class RiskClass(models.TextChoices): I="I","Class I"; II="II","Class II"; III="III","Class III"
    class Status(models.TextChoices): ACTIVE="ACTIVE","Active"; DISCONTINUED="DISCONTINUED","Discontinued"; HOLD="HOLD","Hold"
    name=models.CharField(max_length=200); model_name=models.CharField(max_length=100); manufacturer=models.ForeignKey(Manufacturer,on_delete=models.PROTECT,related_name="devices"); item_code=models.CharField(max_length=80,unique=True); license_number=models.CharField(max_length=100,blank=True); risk_class=models.CharField(max_length=3,choices=RiskClass.choices,default=RiskClass.II); status=models.CharField(max_length=20,choices=Status.choices,default=Status.ACTIVE)
    class Meta: constraints=[models.UniqueConstraint(fields=["manufacturer","model_name"],name="uq_device_mfr_model")]
    def __str__(self): return f"{self.name} ({self.model_name})"
class DeviceIdentifier(models.Model):
    device=models.ForeignKey(MedicalDevice,on_delete=models.CASCADE,related_name="identifiers"); udi_di=models.CharField(max_length=100,unique=True); issuing_agency=models.CharField(max_length=30,default="GS1")
    def __str__(self): return self.udi_di
class ProductionLot(models.Model):
    device=models.ForeignKey(MedicalDevice,on_delete=models.PROTECT,related_name="lots"); lot_number=models.CharField(max_length=100); manufactured_at=models.DateField(); expires_at=models.DateField(null=True,blank=True)
    class Meta: constraints=[models.UniqueConstraint(fields=["device","lot_number"],name="uq_device_lot")]
    def clean(self):
        if self.expires_at and self.expires_at < self.manufactured_at: raise ValidationError({"expires_at":"사용기한은 제조일 이후여야 합니다."})
    def __str__(self): return self.lot_number
class SerialNumber(models.Model):
    lot=models.ForeignKey(ProductionLot,on_delete=models.PROTECT,related_name="serials"); serial_number=models.CharField(max_length=120)
    class Meta: constraints=[models.UniqueConstraint(fields=["lot","serial_number"],name="uq_lot_serial")]
    def __str__(self): return self.serial_number
