import pytest
from datetime import date
from apps.accounts.models import User
from apps.devices.models import Manufacturer,MedicalDevice,DeviceIdentifier,ProductionLot,SerialNumber
from apps.organizations.models import CustomerOrganization
from apps.shipments.models import Shipment,ShipmentItem
@pytest.fixture
def data(db):
    staff=User.objects.create_user("staff",password="SamplePass!23",role="STAFF")
    qa=User.objects.create_user("qa",password="SamplePass!23",role="RA_QA")
    admin=User.objects.create_user("admin",password="SamplePass!23",role="ADMIN")
    m=Manufacturer.objects.create(name="가상 메디텍")
    d=MedicalDevice.objects.create(name="가상 주입펌프",model_name="VF-100",manufacturer=m,item_code="VIRTUAL-001")
    udi=DeviceIdentifier.objects.create(device=d,udi_di="08801234567890")
    lot=ProductionLot.objects.create(device=d,lot_number="LOT-2026-A",manufactured_at=date(2026,1,1),expires_at=date(2029,1,1))
    serial=SerialNumber.objects.create(lot=lot,serial_number="SN-0001")
    org=CustomerOrganization.objects.create(name="가상 미래병원",kind="HOSPITAL")
    shipment=Shipment.objects.create(shipment_number="SHIP-001",organization=org,shipped_at=date(2026,2,1),created_by=staff)
    item=ShipmentItem.objects.create(shipment=shipment,device_identifier=udi,lot=lot,serial=serial,quantity=1)
    return locals()
