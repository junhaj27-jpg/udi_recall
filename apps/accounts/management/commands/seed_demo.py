from datetime import date
from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group
from apps.accounts.models import User
from apps.devices.models import Manufacturer,MedicalDevice,DeviceIdentifier,ProductionLot,SerialNumber
from apps.organizations.models import CustomerOrganization
from apps.shipments.models import Shipment,ShipmentItem
class Command(BaseCommand):
    help="가상 데모 데이터와 역할별 계정을 생성합니다."
    def handle(self,*args,**kwargs):
        users={}
        for username,role in [("staff","STAFF"),("raqa","RA_QA"),("admin","ADMIN")]:
            group,_=Group.objects.get_or_create(name=role);u,_=User.objects.get_or_create(username=username,defaults={"role":role});u.role=role;u.set_password("DemoPass!2026");u.save();u.groups.add(group);users[role]=u
        m,_=Manufacturer.objects.get_or_create(name="가상 새빛메디컬",defaults={"country":"대한민국"});d,_=MedicalDevice.objects.get_or_create(manufacturer=m,model_name="VP-100",defaults={"name":"가상 정밀주입펌프","item_code":"DEMO-VP100"});udi,_=DeviceIdentifier.objects.get_or_create(device=d,udi_di="08800000000001");lot,_=ProductionLot.objects.get_or_create(device=d,lot_number="DEMO-LOT-2601",defaults={"manufactured_at":date(2026,1,10),"expires_at":date(2029,1,9)});serial,_=SerialNumber.objects.get_or_create(lot=lot,serial_number="DEMO-SN-0001");org,_=CustomerOrganization.objects.get_or_create(name="가상 한빛병원",defaults={"kind":"HOSPITAL"});s,_=Shipment.objects.get_or_create(shipment_number="DEMO-SHIP-001",defaults={"organization":org,"shipped_at":date(2026,2,1),"created_by":users["STAFF"]});ShipmentItem.objects.get_or_create(shipment=s,lot=lot,serial=serial,defaults={"device_identifier":udi,"quantity":1});self.stdout.write(self.style.SUCCESS("데모 데이터 생성 완료"))
