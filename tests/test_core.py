import io,pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from apps.audits.models import AuditLog
from apps.devices.models import DeviceIdentifier
from apps.devices.csv_services import import_devices_csv
from apps.recalls.models import Recall,RecallScope,RecallAction,Attachment
from apps.recalls.services import build_targets,transition_recall,approve_recall
from apps.reports.services import generate_docx,generate_pdf
@pytest.mark.django_db
def test_udi_unique(data):
    with pytest.raises(IntegrityError):DeviceIdentifier.objects.create(device=data["d"],udi_di=data["udi"].udi_di)
@pytest.mark.django_db
def test_api_auth_and_role(client,data):
    assert client.get("/api/devices/").status_code in {401,403};client.force_login(data["staff"]);assert client.get("/api/devices/?search=0880").status_code==200;assert client.post("/api/devices/",{}).status_code==403
@pytest.mark.django_db
def test_targets_idempotent_and_quantities(data):
    r=Recall.objects.create(title="가상 리콜",reason="가상 결함",risk_class="II",created_by=data["qa"]);RecallScope.objects.create(recall=r,lot=data["lot"]);assert build_targets(r.pk,data["qa"])==1;assert build_targets(r.pk,data["qa"])==0;RecallAction.objects.create(target=r.targets.get(),assignee=data["staff"],recovered_quantity=1,outcome="RECOVERED");assert (r.expected_quantity,r.recovered_quantity,r.unrecovered_quantity)==(1,1,0)
@pytest.mark.django_db
def test_action_limit(data):
    r=Recall.objects.create(title="R",reason="x",risk_class="II",created_by=data["qa"]);RecallScope.objects.create(recall=r,lot=data["lot"]);build_targets(r.pk);a=RecallAction(target=r.targets.get(),assignee=data["staff"],recovered_quantity=2)
    with pytest.raises(ValidationError):a.full_clean()
@pytest.mark.django_db
def test_transition_and_separation(data):
    r=Recall.objects.create(title="R",reason="x",risk_class="II",created_by=data["qa"]);transition_recall(r.pk,"REVIEW",data["qa"])
    with pytest.raises(ValidationError):approve_recall(r.pk,"REVIEW",data["qa"])
    assert approve_recall(r.pk,"REVIEW",data["admin"])
    with pytest.raises(ValidationError):transition_recall(r.pk,"CLOSED",data["admin"])
@pytest.mark.django_db
def test_audit_immutable(data):
    log=AuditLog.objects.create(actor=data["staff"],action="CREATE",resource_type="X")
    with pytest.raises(ValidationError):log.save()
    with pytest.raises(ValidationError):log.delete()
@pytest.mark.django_db
def test_csv_and_reports(data):
    good=io.BytesIO("manufacturer,name,model_name,item_code,udi_di\n가상사2,제품2,M2,I2,U2\n".encode("utf-8-sig"));assert import_devices_csv(good)["created"]==1
    r=Recall.objects.create(title="보고서",reason="사유",risk_class="III",created_by=data["qa"]);RecallScope.objects.create(recall=r,lot=data["lot"]);build_targets(r.pk);assert generate_docx(r,data["qa"]).read(2)==b"PK";assert generate_pdf(r,data["qa"]).read(4)==b"%PDF"
@pytest.mark.django_db
def test_attachment_extension(data):
    from django.core.files.uploadedfile import SimpleUploadedFile
    r=Recall.objects.create(title="R",reason="x",risk_class="II",created_by=data["qa"]);a=Attachment(recall=r,file=SimpleUploadedFile("../bad.exe",b"x"),uploaded_by=data["qa"])
    with pytest.raises(ValidationError):a.full_clean()
