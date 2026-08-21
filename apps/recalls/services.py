from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from apps.audits.models import AuditLog
from apps.shipments.models import ShipmentItem
from .models import Recall, RecallTarget, Approval

TRANSITIONS={"DRAFT":{"REVIEW"},"REVIEW":{"DRAFT","APPROVED"},"APPROVED":{"IN_PROGRESS"},"IN_PROGRESS":{"COMPLETED"},"COMPLETED":{"CLOSED"},"CLOSED":set()}
@transaction.atomic
def build_targets(recall_id, actor=None):
    recall=Recall.objects.select_for_update().select_related("scope").get(pk=recall_id); s=recall.scope
    qs=ShipmentItem.objects.select_related("shipment__organization","lot","serial","device_identifier")
    if s.udi_id: qs=qs.filter(device_identifier=s.udi)
    if s.lot_id: qs=qs.filter(lot=s.lot)
    if s.serial_from: qs=qs.filter(serial__serial_number__gte=s.serial_from,serial__serial_number__lte=s.serial_to)
    if s.manufactured_from: qs=qs.filter(lot__manufactured_at__gte=s.manufactured_from)
    if s.manufactured_to: qs=qs.filter(lot__manufactured_at__lte=s.manufactured_to)
    if s.organization_id: qs=qs.filter(shipment__organization=s.organization)
    created=0
    for item in qs:
        _,was_created=RecallTarget.objects.get_or_create(recall=recall,shipment_item=item,defaults={"organization":item.shipment.organization,"expected_quantity":item.quantity}); created+=int(was_created)
    AuditLog.objects.create(actor=actor,action="CREATE",resource_type="RecallTarget",resource_id=str(recall.pk),after={"created":created})
    return created
@transaction.atomic
def transition_recall(recall_id,new_status,actor):
    recall=Recall.objects.select_for_update().get(pk=recall_id); old=recall.status
    if new_status not in TRANSITIONS[old]: raise ValidationError(f"허용되지 않은 상태 변경: {old} → {new_status}")
    if new_status in {"APPROVED","CLOSED"} and getattr(actor,"role",None)!="ADMIN": raise ValidationError("관리자 승인 권한이 필요합니다.")
    recall.status=new_status; recall.version+=1; recall.save(update_fields=["status","version","updated_at"])
    AuditLog.objects.create(actor=actor,action="UPDATE",resource_type="Recall",resource_id=str(recall.pk),before={"status":old},after={"status":new_status})
    return recall
@transaction.atomic
def approve_recall(recall_id,kind,actor,comment=""):
    if getattr(actor,"role",None)!="ADMIN": raise ValidationError("관리자만 리콜을 승인할 수 있습니다.")
    recall=Recall.objects.select_for_update().get(pk=recall_id)
    approval=Approval(recall=recall,kind=kind,approver=actor,comment=comment); approval.full_clean(); approval.save()
    AuditLog.objects.create(actor=actor,action="APPROVE",resource_type="Recall",resource_id=str(recall.pk),after={"kind":kind,"at":timezone.now().isoformat()})
    return approval
def effectiveness_metrics(recall):
    total=recall.checks.count(); contacted=recall.checks.filter(contacted=True).count(); confirmed=recall.checks.filter(action_confirmed=True).count()
    return {"sample_count":total,"response_rate":round(contacted*100/total,1) if total else 0,"success_rate":round(confirmed*100/contacted,1) if contacted else 0}
