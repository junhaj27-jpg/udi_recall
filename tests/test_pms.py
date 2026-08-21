from datetime import timedelta
import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.utils import timezone
from apps.accounts.models import User
from apps.audits.models import AuditLog
from apps.pms.models import AIAnalysisResult,CAPA,CAPAApproval,CAPAEffectivenessEvaluation,CaseAttachment,IncidentCase,Investigation,InAppNotification,PMSReport,RiskAssessment,SafetySignal,SignalDetectionRule,deadline_state
from apps.pms.notifications import generate_deadline_notifications
from apps.pms.reports import generate_pms_reports
from apps.pms.services import decide_capa,detect_safety_signals,request_capa_review,transition_case
from apps.recalls.models import Recall
from apps.recalls.services import approve_recall
from apps.pms.spreadsheets import import_incidents,safe_cell

@pytest.fixture
def pms_data(data):
    analyst=User.objects.create_user("analyst",password="SamplePass!23",role="ANALYST")
    case=IncidentCase.objects.create(occurred_at=timezone.now()-timedelta(days=2),received_at=timezone.now()-timedelta(days=1),device=data["d"],lot=data["lot"],serial=data["serial"],description="가상 이상사례",patient_pseudonym="PSEUDO-001",created_by=data["staff"])
    return {**data,"analyst":analyst,"case":case}

@pytest.mark.django_db
def test_case_number_is_automatic_and_unique(pms_data):
    first=pms_data["case"]
    second=IncidentCase.objects.create(occurred_at=timezone.now(),device=pms_data["d"],description="두 번째",patient_pseudonym="PSEUDO-002",created_by=pms_data["staff"])
    assert first.case_number.startswith("PMS-") and first.case_number!=second.case_number
    with pytest.raises(IntegrityError):IncidentCase.objects.create(case_number=first.case_number,occurred_at=timezone.now(),device=pms_data["d"],description="중복",patient_pseudonym="PSEUDO-003",created_by=pms_data["staff"])

@pytest.mark.django_db
@pytest.mark.parametrize("severity,probability,score,grade",[(1,1,1,"LOW"),(3,2,6,"MEDIUM"),(4,4,16,"HIGH"),(5,5,25,"CRITICAL")])
def test_risk_score_and_grade(pms_data,severity,probability,score,grade):
    risk=RiskAssessment.objects.create(case=pms_data["case"],severity=severity,probability=probability,rationale="근거",assessed_by=pms_data["qa"])
    assert (risk.score,risk.grade)==(score,grade)

@pytest.mark.django_db
def test_invalid_case_transition_and_incomplete_investigation(pms_data):
    case=pms_data["case"]
    with pytest.raises(ValidationError):transition_case(case.pk,"CAPA",pms_data["qa"])
    case.status="INVESTIGATION";case.save(update_fields=["status"])
    Investigation.objects.create(case=case,investigator=pms_data["analyst"],investigation_detail="조사 중",root_cause="",method="FIVE_WHY")
    with pytest.raises(ValidationError):transition_case(case.pk,"CAPA",pms_data["qa"])

@pytest.mark.django_db
def test_capa_review_requires_investigation(pms_data):
    capa=CAPA.objects.create(case=pms_data["case"],action_type="CORRECTIVE",assignee=pms_data["analyst"],due_date=timezone.localdate()+timedelta(days=3),action_detail="조치",created_by=pms_data["qa"])
    with pytest.raises(ValidationError):request_capa_review(capa.pk,pms_data["qa"])

@pytest.mark.django_db
def test_author_cannot_approve_and_rejection_reason_required(pms_data):
    case=pms_data["case"]
    Investigation.objects.create(case=case,investigator=pms_data["analyst"],investigation_detail="완료",root_cause="원인",method="FIVE_WHY",completed_at=timezone.now())
    capa=CAPA.objects.create(case=case,action_type="PREVENTIVE",assignee=pms_data["analyst"],due_date=timezone.localdate()+timedelta(days=3),action_detail="조치",created_by=pms_data["qa"])
    request_capa_review(capa.pk,pms_data["qa"])
    with pytest.raises(ValidationError):decide_capa(capa.pk,pms_data["qa"],True,"본인 승인")
    with pytest.raises(ValidationError):decide_capa(capa.pk,pms_data["admin"],False,"")
    rejected=decide_capa(capa.pk,pms_data["admin"],False,"효과성 근거 보완 필요")
    assert rejected.status=="REJECTED" and rejected.rejection_reason

@pytest.mark.django_db
def test_high_risk_case_needs_admin_approval_to_close(pms_data):
    case=pms_data["case"];case.status="REPORTED";case.save(update_fields=["status"])
    RiskAssessment.objects.create(case=case,severity=5,probability=4,rationale="고위험",assessed_by=pms_data["qa"])
    with pytest.raises(ValidationError):transition_case(case.pk,"CLOSED",pms_data["qa"])
    capa=CAPA.objects.create(case=case,action_type="CORRECTIVE",assignee=pms_data["analyst"],due_date=timezone.localdate(),action_detail="조치",status="APPROVED",created_by=pms_data["qa"])
    CAPAApproval.objects.create(capa=capa,decision="APPROVE",approver=pms_data["admin"],comment="종료 가능")
    assert transition_case(case.pk,"CLOSED",pms_data["admin"]).status=="CLOSED"

@pytest.mark.django_db
def test_capa_overdue(pms_data):
    capa=CAPA.objects.create(case=pms_data["case"],action_type="CORRECTIVE",assignee=pms_data["analyst"],due_date=timezone.localdate()-timedelta(days=1),action_detail="지연",created_by=pms_data["qa"])
    assert capa.is_overdue
    capa.status="COMPLETED";capa.completed_at=timezone.now();assert not capa.is_overdue

@pytest.mark.django_db
def test_deadline_states_and_notifications_are_unique(pms_data):
    today=timezone.localdate()
    assert deadline_state(today+timedelta(days=7),today)=="DUE_7"
    assert deadline_state(today+timedelta(days=3),today)=="DUE_3"
    assert deadline_state(today,today)=="TODAY"
    assert deadline_state(today-timedelta(days=1),today)=="OVERDUE"
    CAPA.objects.create(case=pms_data["case"],action_type="CORRECTIVE",assignee=pms_data["analyst"],due_date=today+timedelta(days=3),action_detail="알림 테스트",created_by=pms_data["qa"])
    assert generate_deadline_notifications()==1
    assert generate_deadline_notifications()==0
    assert InAppNotification.objects.filter(recipient=pms_data["analyst"],milestone="DUE_3").count()==1

@pytest.mark.django_db
def test_approval_notification_is_assigned_to_admin(pms_data):
    capa=CAPA.objects.create(case=pms_data["case"],action_type="PREVENTIVE",assignee=pms_data["analyst"],due_date=timezone.localdate(),action_detail="승인 대기",status="REVIEW_REQUESTED",created_by=pms_data["qa"])
    generate_deadline_notifications()
    assert InAppNotification.objects.filter(recipient=pms_data["admin"],task_type="APPROVAL",object_id=capa.pk).exists()

@pytest.mark.django_db
def test_report_version_preserved_and_audited(pms_data,settings):
    settings.MEDIA_ROOT=settings.BASE_DIR/"media"/"test"
    first=generate_pms_reports(pms_data["case"].pk,pms_data["qa"])
    second=generate_pms_reports(pms_data["case"].pk,pms_data["qa"])
    assert [r.version for r in first]==[1,1] and [r.version for r in second]==[2,2]
    assert PMSReport.objects.filter(case=pms_data["case"]).count()==4
    assert AuditLog.objects.filter(resource_type="PMSReport",action="GENERATE").count()==2

@pytest.mark.django_db
def test_attachment_extension_and_mime(pms_data):
    invalid=CaseAttachment(case=pms_data["case"],file=SimpleUploadedFile("evidence.exe",b"x",content_type="application/octet-stream"),uploaded_by=pms_data["qa"])
    with pytest.raises(ValidationError):invalid.full_clean()
    wrong_mime=CaseAttachment(case=pms_data["case"],file=SimpleUploadedFile("evidence.pdf",b"x",content_type="application/x-msdownload"),uploaded_by=pms_data["qa"])
    with pytest.raises(ValidationError):wrong_mime.full_clean()

@pytest.mark.django_db
def test_pms_api_permissions_and_validation(client,pms_data):
    client.force_login(pms_data["staff"])
    assert client.get("/api/pms/cases/").status_code==200
    assert client.post("/api/pms/ai-results/",{}).status_code==403
    client.force_login(pms_data["analyst"])
    payload={"case":pms_data["case"].pk,"model_name":"MRI-Net","model_version":"1.0","executed_at":timezone.now().isoformat(),"input_data_type":"MRI","prediction":{"class":"change"},"confidence":"0.9100","status":"SUCCEEDED"}
    response=client.post("/api/pms/ai-results/",payload,content_type="application/json")
    assert response.status_code==201
    bad={**payload,"model_version":"1.1","confidence":"1.5000"}
    assert client.post("/api/pms/ai-results/",bad,content_type="application/json").status_code==400

@pytest.mark.django_db
def test_csv_import_partial_result_and_formula_escape(pms_data):
    header="의료기기 모델명,LOT,시리얼번호,발생일,접수일,사건내용,환자 비식별 ID\n"
    good=f'{pms_data["d"].model_name},{pms_data["lot"].lot_number},{pms_data["serial"].serial_number},2026-08-01T09:00:00,2026-08-01T10:00:00,가상 사례,SAFE-001\n'
    bad=f'{pms_data["d"].model_name},,,잘못된날짜,2026-08-01T10:00:00,오류 사례,SAFE-002\n'
    upload=SimpleUploadedFile("cases.csv",(header+good+bad).encode("utf-8-sig"),content_type="text/csv")
    results=import_incidents(upload,pms_data["qa"])
    assert [r["success"] for r in results]==[True,False]
    assert safe_cell("=HYPERLINK(\"bad\")").startswith("'")

@pytest.mark.django_db
def test_repeated_lot_events_create_signal_and_priority_notification(pms_data):
    case=pms_data["case"]; case.event_type="FLOW_INTERRUPTION"; case.save(update_fields=["event_type"])
    for i in range(2):
        IncidentCase.objects.create(occurred_at=timezone.now()-timedelta(days=i),device=pms_data["d"],lot=pms_data["lot"],event_type="FLOW_INTERRUPTION",description="반복",patient_pseudonym=f"SAFE-{i}",created_by=pms_data["staff"])
    SignalDetectionRule.objects.create(name="30일 3건",window_days=30,threshold=3,created_by=pms_data["admin"])
    signals=detect_safety_signals(pms_data["admin"])
    assert len(signals)==1 and signals[0].count_30d==3
    first=generate_deadline_notifications(); second=generate_deadline_notifications()
    assert first>=2 and second==0
    assert InAppNotification.objects.filter(task_type="RECALL_REVIEW",milestone="PRIORITY").exists()

@pytest.mark.django_db
def test_non_admin_cannot_approve_recall(pms_data):
    recall=Recall.objects.create(title="검토",reason="반복",risk_class="II",created_by=pms_data["qa"])
    with pytest.raises(ValidationError): approve_recall(recall.pk,"APPROVAL",pms_data["staff"])

@pytest.mark.django_db
def test_completed_capa_effectiveness_blocks_close_and_report_snapshot_is_preserved(pms_data,settings):
    case=pms_data["case"]; case.status="REPORTED"; case.save(update_fields=["status"])
    capa=CAPA.objects.create(case=case,action_type="CORRECTIVE",assignee=pms_data["analyst"],due_date=timezone.localdate(),action_detail="완료",status="COMPLETED",completed_at=timezone.now(),created_by=pms_data["qa"])
    with pytest.raises(ValidationError): transition_case(case.pk,"CLOSED",pms_data["admin"])
    CAPAEffectivenessEvaluation.objects.create(capa=capa,scheduled_date=timezone.localdate(),evaluator=pms_data["qa"],method="재발 확인",result="EFFECTIVE",evaluated_at=timezone.now())
    settings.MEDIA_ROOT=settings.BASE_DIR/"media"/"test"
    reports=generate_pms_reports(case.pk,pms_data["qa"],report_type=PMSReport.Type.CAPA)
    original=reports[0].snapshot.copy(); case.description="변경된 사건"; case.save(update_fields=["description"]); reports[0].refresh_from_db()
    assert reports[0].snapshot==original and reports[0].report_type=="CAPA"
