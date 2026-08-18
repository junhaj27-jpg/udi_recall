import csv,io
from django.db import transaction
from apps.devices.models import Manufacturer,MedicalDevice,DeviceIdentifier
REQUIRED={"manufacturer","name","model_name","item_code","udi_di"}
@transaction.atomic
def import_devices_csv(file_obj):
    text=io.TextIOWrapper(file_obj,encoding="utf-8-sig",newline=""); rows=list(csv.DictReader(text)); errors=[]
    if not rows:return {"created":0,"errors":[{"row":1,"reason":"데이터가 없습니다."}]}
    missing=REQUIRED-set(rows[0])
    if missing:return {"created":0,"errors":[{"row":1,"reason":f"필수 컬럼 누락: {', '.join(sorted(missing))}"}]}
    seen=set()
    for number,row in enumerate(rows,2):
        if not all(row.get(k,"").strip() for k in REQUIRED):errors.append({"row":number,"reason":"필수 값 누락"})
        if row.get("udi_di") in seen:errors.append({"row":number,"reason":"파일 내 UDI 중복"})
        seen.add(row.get("udi_di"))
        if DeviceIdentifier.objects.filter(udi_di=row.get("udi_di")).exists():errors.append({"row":number,"reason":"이미 존재하는 UDI"})
    if errors:transaction.set_rollback(True);return {"created":0,"errors":errors}
    for row in rows:
        m,_=Manufacturer.objects.get_or_create(name=row["manufacturer"].strip());d=MedicalDevice.objects.create(manufacturer=m,name=row["name"].strip(),model_name=row["model_name"].strip(),item_code=row["item_code"].strip());DeviceIdentifier.objects.create(device=d,udi_di=row["udi_di"].strip())
    return {"created":len(rows),"errors":[]}
