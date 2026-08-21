from django.core.exceptions import ValidationError
from datetime import timedelta
from django.db import models, transaction
from django.utils import timezone
from apps.audits.models import AuditLog
from .models import AIAnalysisResult, CAPA, CAPAApproval, IncidentCase, SafetySignal, SignalDetectionRule

CASE_TRANSITIONS = {
    IncidentCase.Status.RECEIVED: {IncidentCase.Status.REVIEW},
    IncidentCase.Status.REVIEW: {IncidentCase.Status.INVESTIGATION},
    IncidentCase.Status.INVESTIGATION: {IncidentCase.Status.CAPA},
    IncidentCase.Status.CAPA: {IncidentCase.Status.PENDING_APPROVAL},
    IncidentCase.Status.PENDING_APPROVAL: {IncidentCase.Status.CAPA, IncidentCase.Status.REPORTED},
    IncidentCase.Status.REPORTED: {IncidentCase.Status.CLOSED},
    IncidentCase.Status.CLOSED: set(),
}

def audit(actor, action, resource, resource_id, before=None, after=None):
    safe_before = before or {}
    safe_after = after or {}
    for values in (safe_before, safe_after):
        values.pop("patient_pseudonym", None)
        values.pop("description", None)
    return AuditLog.objects.create(actor=actor, action=action, resource_type=resource, resource_id=str(resource_id), before=safe_before, after=safe_after)

@transaction.atomic
def transition_case(case_id, new_status, actor):
    case = IncidentCase.objects.select_for_update().get(pk=case_id)
    if actor.role not in {"RA_QA", "ADMIN"}:
        raise ValidationError("사례 업무 단계 변경 권한이 없습니다.")
    old_status = case.status
    if new_status not in CASE_TRANSITIONS[old_status]:
        raise ValidationError(f"허용되지 않은 사례 상태 변경: {old_status} → {new_status}")
    if new_status in {IncidentCase.Status.CAPA, IncidentCase.Status.PENDING_APPROVAL}:
        investigation = getattr(case, "investigation", None)
        if not investigation or not investigation.is_complete:
            raise ValidationError("조사를 완료한 후 CAPA 단계로 이동할 수 있습니다.")
    if new_status == IncidentCase.Status.PENDING_APPROVAL and not case.capas.exists():
        raise ValidationError("하나 이상의 CAPA가 필요합니다.")
    if new_status == IncidentCase.Status.REPORTED and not case.capas.filter(status=CAPA.Status.APPROVED).exists():
        raise ValidationError("승인된 CAPA가 필요합니다.")
    if new_status == IncidentCase.Status.CLOSED:
        risk = getattr(case, "risk_assessment", None)
        if risk and risk.grade in {risk.Grade.HIGH, risk.Grade.CRITICAL}:
            has_admin = CAPAApproval.objects.filter(capa__case=case, decision=CAPAApproval.Decision.APPROVE, approver__role="ADMIN").exists()
            if not has_admin:
                raise ValidationError("고위험 사례 종료에는 관리자 승인이 필요합니다.")
        incomplete = case.capas.filter(status=CAPA.Status.COMPLETED, effectiveness_checks__isnull=True).exists() or case.capas.filter(status=CAPA.Status.COMPLETED, effectiveness_checks__evaluated_at__isnull=True).exists()
        if incomplete:
            raise ValidationError("필수 CAPA 효과성 평가를 완료한 후 종료할 수 있습니다.")
    case.status = new_status
    case.save(update_fields=["status", "updated_at"])
    audit(actor, "UPDATE", "IncidentCase", case.pk, {"status": old_status}, {"status": new_status})
    return case

@transaction.atomic
def review_ai_result(result_id, actor, comment=""):
    result = AIAnalysisResult.objects.select_for_update().get(pk=result_id)
    if actor.role not in {"ANALYST", "RA_QA", "ADMIN"}:
        raise ValidationError("AI 분석 결과 검토 권한이 없습니다.")
    old = result.status
    result.human_reviewed = True
    result.reviewer = actor
    result.reviewed_at = timezone.now()
    result.review_comment = comment
    result.status = AIAnalysisResult.Status.REVIEWED
    result.save(update_fields=["human_reviewed", "reviewer", "reviewed_at", "review_comment", "status"])
    audit(actor, "UPDATE", "AIAnalysisResult", result.pk, {"status": old}, {"status": result.status, "human_reviewed": True})
    return result

@transaction.atomic
def request_capa_review(capa_id, actor):
    capa = CAPA.objects.select_for_update().get(pk=capa_id)
    if actor.role not in {"RA_QA", "ADMIN"}:
        raise ValidationError("CAPA 검토요청 권한이 없습니다.")
    if capa.status not in {CAPA.Status.DRAFT, CAPA.Status.REJECTED}:
        raise ValidationError("작성 또는 반려 상태에서만 검토를 요청할 수 있습니다.")
    investigation = getattr(capa.case, "investigation", None)
    if not investigation or not investigation.is_complete:
        raise ValidationError("조사가 완료되지 않아 CAPA 검토를 요청할 수 없습니다.")
    old = capa.status
    capa.status = CAPA.Status.REVIEW_REQUESTED
    capa.rejection_reason = ""
    capa.save(update_fields=["status", "rejection_reason", "updated_at"])
    audit(actor, "UPDATE", "CAPA", capa.pk, {"status": old}, {"status": capa.status})
    return capa

@transaction.atomic
def detect_safety_signals(actor=None):
    now=timezone.now();created=[]
    for rule in SignalDetectionRule.objects.filter(is_active=True):
        groups=(IncidentCase.objects.filter(occurred_at__gte=now-timedelta(days=rule.window_days)).values("device_id","lot_id","event_type").annotate(total=models.Count("id")).filter(total__gte=rule.threshold))
        for group in groups:
            base=IncidentCase.objects.filter(device_id=group["device_id"],lot_id=group["lot_id"],event_type=group["event_type"])
            signal,_=SafetySignal.objects.update_or_create(rule=rule,device_id=group["device_id"],lot_id=group["lot_id"],event_type=group["event_type"],defaults={"count_30d":base.filter(occurred_at__gte=now-timedelta(days=30)).count(),"count_90d":base.filter(occurred_at__gte=now-timedelta(days=90)).count(),"count_365d":base.filter(occurred_at__gte=now-timedelta(days=365)).count()})
            created.append(signal)
    if actor: audit(actor,"CREATE","SafetySignal","batch",after={"count":len(created)})
    return created

@transaction.atomic
def decide_capa(capa_id, actor, approve, comment=""):
    capa = CAPA.objects.select_for_update().select_related("case", "created_by").get(pk=capa_id)
    if actor.role != "ADMIN":
        raise ValidationError("CAPA 승인 권한이 없습니다.")
    if capa.status != CAPA.Status.REVIEW_REQUESTED:
        raise ValidationError("검토요청 상태의 CAPA만 승인 또는 반려할 수 있습니다.")
    decision = CAPAApproval.Decision.APPROVE if approve else CAPAApproval.Decision.REJECT
    approval = CAPAApproval(capa=capa, decision=decision, approver=actor, comment=comment)
    approval.full_clean()
    approval.save()
    old = capa.status
    capa.status = CAPA.Status.APPROVED if approve else CAPA.Status.REJECTED
    capa.rejection_reason = "" if approve else comment
    capa.full_clean()
    capa.save(update_fields=["status", "rejection_reason", "updated_at"])
    audit(actor, "APPROVE" if approve else "UPDATE", "CAPA", capa.pk, {"status": old}, {"status": capa.status, "decision": decision})
    return capa

@transaction.atomic
def complete_capa(capa_id, actor, effectiveness_evaluation):
    capa = CAPA.objects.select_for_update().get(pk=capa_id)
    if actor.role not in {"RA_QA", "ADMIN"}:
        raise ValidationError("CAPA 완료 권한이 없습니다.")
    if capa.status != CAPA.Status.APPROVED:
        raise ValidationError("승인된 CAPA만 완료할 수 있습니다.")
    if not effectiveness_evaluation.strip():
        raise ValidationError("완료 시 효과성 평가가 필요합니다.")
    old = capa.status
    capa.status = CAPA.Status.COMPLETED
    capa.completed_at = timezone.now()
    capa.effectiveness_evaluation = effectiveness_evaluation
    capa.full_clean()
    capa.save(update_fields=["status", "completed_at", "effectiveness_evaluation", "updated_at"])
    audit(actor, "UPDATE", "CAPA", capa.pk, {"status": old}, {"status": capa.status, "completed_at": capa.completed_at.isoformat()})
    return capa
