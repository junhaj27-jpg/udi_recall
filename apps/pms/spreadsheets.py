import csv
from datetime import datetime
from io import BytesIO,TextIOWrapper
from django.db import transaction
from django.utils import timezone
from openpyxl import Workbook,load_workbook
from apps.devices.models import MedicalDevice,ProductionLot,SerialNumber
from .models import CAPA,IncidentCase

HEADERS=["의료기기 모델명","LOT","시리얼번호","발생일","접수일","사건내용","환자 비식별 ID"]
def safe_cell(value):
    if isinstance(value,str) and value[:1] in ("=","+","-","@"): return "'"+value
    return value
def read_rows(upload):
    if upload.name.lower().endswith(".csv"):
        return list(csv.DictReader(TextIOWrapper(upload.file,encoding="utf-8-sig")))
    if not upload.name.lower().endswith(".xlsx"): raise ValueError("CSV 또는 XLSX 파일만 지원합니다.")
    sheet=load_workbook(upload.file,read_only=True,data_only=True).active
    values=list(sheet.values);headers=[str(v or "") for v in values[0]]
    return [dict(zip(headers,row)) for row in values[1:]]
def import_incidents(upload,actor):
    rows=read_rows(upload);results=[];valid=[]
    for number,row in enumerate(rows,start=2):
        errors=[]
        missing=[h for h in HEADERS if h not in row]
        if missing: errors.append("누락 열: "+", ".join(missing))
        try: device=MedicalDevice.objects.get(model_name=str(row.get(HEADERS[0],"")))
        except MedicalDevice.DoesNotExist: device=None;errors.append("의료기기를 찾을 수 없습니다.")
        def parse(label):
            value=row.get(label)
            if isinstance(value,datetime): return timezone.make_aware(value) if timezone.is_naive(value) else value
            try:return timezone.make_aware(datetime.fromisoformat(str(value)))
            except Exception: errors.append(f"{label} 날짜 형식 오류");return None
        occurred=parse(HEADERS[3]);received=parse(HEADERS[4])
        if occurred and received and occurred>received: errors.append("발생일이 접수일보다 늦습니다.")
        lot=ProductionLot.objects.filter(device=device,lot_number=row.get(HEADERS[1])).first() if device else None
        serial=SerialNumber.objects.filter(lot=lot,serial_number=row.get(HEADERS[2])).first() if lot and row.get(HEADERS[2]) else None
        if errors: results.append({"row":number,"success":False,"errors":errors});continue
        valid.append((number,{"device":device,"lot":lot,"serial":serial,"occurred_at":occurred,"received_at":received,"description":row[HEADERS[5]],"patient_pseudonym":row[HEADERS[6]],"created_by":actor}))
    with transaction.atomic():
        for number,data in valid:
            case=IncidentCase(**data);case.full_clean();case.save();results.append({"row":number,"success":True,"case_number":case.case_number})
    return sorted(results,key=lambda x:x["row"])
def export_workbook():
    wb=Workbook();ws=wb.active;ws.title="이상사례";ws.append(["사건번호",*HEADERS,"상태"])
    for c in IncidentCase.objects.select_related("device","lot","serial"):
        ws.append([safe_cell(c.case_number),safe_cell(c.device.model_name),safe_cell(c.lot.lot_number if c.lot else ""),safe_cell(c.serial.serial_number if c.serial else ""),c.occurred_at.replace(tzinfo=None),c.received_at.replace(tzinfo=None),safe_cell(c.description),safe_cell(c.patient_pseudonym),c.status])
    ws2=wb.create_sheet("CAPA");ws2.append(["사건번호","구분","담당자","기한","상태","내용"])
    for c in CAPA.objects.select_related("case","assignee"):ws2.append([c.case.case_number,c.action_type,c.assignee.username,c.due_date,c.status,safe_cell(c.action_detail)])
    out=BytesIO();wb.save(out);return out.getvalue()
