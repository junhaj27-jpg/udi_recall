import mimetypes
import os
import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from apps.devices.models import MedicalDevice, ProductionLot, SerialNumber

ALLOWED_EXTENSIONS = ["pdf", "docx", "xlsx", "csv", "jpg", "jpeg", "png", "json", "txt"]
ALLOWED_MIME_TYPES = {
    "application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "text/csv", "text/plain",
    "application/json", "image/jpeg", "image/png", "application/octet-stream",
}

def case_upload_path(instance, filename):
    extension = os.path.splitext(os.path.basename(filename))[1].lower()
    return f"pms/{instance.case_id}/{uuid.uuid4().hex}{extension}"

def report_upload_path(instance, filename):
    extension = os.path.splitext(os.path.basename(filename))[1].lower()
    return f"pms-reports/{instance.case_id}/{uuid.uuid4().hex}{extension}"

def validate_secure_file(value):
    if value.size > settings.FILE_UPLOAD_MAX_MEMORY_SIZE:
        raise ValidationError("첨부파일 용량 제한을 초과했습니다.")
    content_type = getattr(value, "content_type", None) or getattr(getattr(value, "file", None), "content_type", None) or mimetypes.guess_type(value.name)[0]
    if content_type not in ALLOWED_MIME_TYPES:
        raise ValidationError("허용되지 않은 MIME 유형입니다.")

class IncidentCase(models.Model):
    class Status(models.TextChoices):
        RECEIVED = "RECEIVED", "접수"
        REVIEW = "REVIEW", "검토"
        INVESTIGATION = "INVESTIGATION", "조사"
        CAPA = "CAPA", "CAPA"
        PENDING_APPROVAL = "PENDING_APPROVAL", "승인대기"
        REPORTED = "REPORTED", "보고완료"
        CLOSED = "CLOSED", "종료"

    case_number = models.CharField(max_length=40, unique=True, editable=False)
    event_type = models.CharField(max_length=100, default="OTHER", db_index=True)
    is_draft = models.BooleanField(default=False)
    occurred_at = models.DateTimeField()
    received_at = models.DateTimeField(default=timezone.now)
    device = models.ForeignKey(MedicalDevice, on_delete=models.PROTECT, related_name="pms_cases")
    lot = models.ForeignKey(ProductionLot, on_delete=models.PROTECT, null=True, blank=True, related_name="pms_cases")
    serial = models.ForeignKey(SerialNumber, on_delete=models.PROTECT, null=True, blank=True, related_name="pms_cases")
    description = models.TextField()
    patient_pseudonym = models.CharField(max_length=100, help_text="비식별 ID만 입력")
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.RECEIVED)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="pms_cases_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-received_at", "-pk"]
        indexes = [models.Index(fields=["status", "received_at"], name="pms_case_status_received")]

    def save(self, *args, **kwargs):
        if not self.case_number:
            self.case_number = f"PMS-{timezone.now():%Y%m%d}-{uuid.uuid4().hex[:10].upper()}"
        super().save(*args, **kwargs)

    def clean(self):
        errors = {}
        if self.occurred_at and self.received_at and self.occurred_at > self.received_at:
            errors["occurred_at"] = "발생일은 접수일보다 늦을 수 없습니다."
        if self.lot_id and self.lot.device_id != self.device_id:
            errors["lot"] = "LOT가 선택한 의료기기에 속하지 않습니다."
        if self.serial_id and (not self.lot_id or self.serial.lot_id != self.lot_id):
            errors["serial"] = "시리얼 번호가 선택한 LOT에 속하지 않습니다."
        if not self.patient_pseudonym.strip():
            errors["patient_pseudonym"] = "환자 비식별 ID가 필요합니다."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.case_number} - {self.get_status_display()}"

class AIAnalysisResult(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "대기"
        SUCCEEDED = "SUCCEEDED", "성공"
        FAILED = "FAILED", "실패"
        REVIEWED = "REVIEWED", "사람 검토 완료"

    case = models.ForeignKey(IncidentCase, on_delete=models.CASCADE, related_name="ai_results")
    model_name = models.CharField(max_length=160)
    model_version = models.CharField(max_length=80)
    executed_at = models.DateTimeField()
    input_data_type = models.CharField(max_length=100)
    prediction = models.JSONField(default=dict)
    confidence = models.DecimalField(max_digits=5, decimal_places=4, validators=[MinValueValidator(0), MaxValueValidator(1)])
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    lesion_volume_mm3 = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    change_rate_percent = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True)
    mask_file_path = models.CharField(max_length=500, blank=True)
    human_reviewed = models.BooleanField(default=False)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="ai_results_reviewed")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_comment = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="ai_results_created")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["case", "model_name", "model_version", "executed_at"], name="uq_pms_ai_execution")]

    def clean(self):
        if self.human_reviewed and not self.reviewer_id:
            raise ValidationError({"reviewer": "사람 검토 완료 시 검토자가 필요합니다."})

class RiskAssessment(models.Model):
    class Grade(models.TextChoices):
        LOW = "LOW", "낮음"
        MEDIUM = "MEDIUM", "중간"
        HIGH = "HIGH", "높음"
        CRITICAL = "CRITICAL", "치명적"

    case = models.OneToOneField(IncidentCase, on_delete=models.CASCADE, related_name="risk_assessment")
    severity = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    probability = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    score = models.PositiveSmallIntegerField(editable=False)
    grade = models.CharField(max_length=10, choices=Grade.choices, editable=False)
    rationale = models.TextField()
    assessed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="risk_assessments")
    assessed_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        self.score = self.severity * self.probability
        self.grade = self.grade_for_score(self.score)
        super().save(*args, **kwargs)

    @staticmethod
    def grade_for_score(score):
        if score <= 4:
            return RiskAssessment.Grade.LOW
        if score <= 9:
            return RiskAssessment.Grade.MEDIUM
        if score <= 16:
            return RiskAssessment.Grade.HIGH
        return RiskAssessment.Grade.CRITICAL

class Investigation(models.Model):
    class Method(models.TextChoices):
        FIVE_WHY = "FIVE_WHY", "5 Why"
        FISHBONE = "FISHBONE", "Fishbone"
        OTHER = "OTHER", "기타"

    case = models.OneToOneField(IncidentCase, on_delete=models.CASCADE, related_name="investigation")
    investigator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="investigations")
    due_date = models.DateField(default=timezone.localdate)
    investigation_detail = models.TextField()
    root_cause = models.TextField()
    method = models.CharField(max_length=20, choices=Method.choices)
    analysis_data = models.JSONField(default=dict, help_text="5 Why 질문·답변 또는 Fishbone 범주")
    evidence_summary = models.TextField(blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def is_complete(self):
        return bool(self.completed_at and self.root_cause.strip())

    @property
    def is_overdue(self):
        return not self.is_complete and self.due_date < timezone.localdate()

    @property
    def deadline_state(self):
        return deadline_state(self.due_date)

class CAPA(models.Model):
    class ActionType(models.TextChoices):
        CORRECTIVE = "CORRECTIVE", "시정조치"
        PREVENTIVE = "PREVENTIVE", "예방조치"
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "작성"
        REVIEW_REQUESTED = "REVIEW_REQUESTED", "검토요청"
        APPROVED = "APPROVED", "승인"
        REJECTED = "REJECTED", "반려"
        COMPLETED = "COMPLETED", "완료"

    case = models.ForeignKey(IncidentCase, on_delete=models.CASCADE, related_name="capas")
    action_type = models.CharField(max_length=20, choices=ActionType.choices)
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="capas_assigned")
    due_date = models.DateField()
    action_detail = models.TextField()
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.DRAFT)
    completed_at = models.DateTimeField(null=True, blank=True)
    effectiveness_evaluation = models.TextField(blank=True)
    rejection_reason = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="capas_created")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def is_overdue(self):
        return self.status not in {self.Status.APPROVED, self.Status.COMPLETED} and self.due_date < timezone.localdate()

    @property
    def deadline_state(self):
        return deadline_state(self.due_date)

    def clean(self):
        if self.status == self.Status.REJECTED and not self.rejection_reason.strip():
            raise ValidationError({"rejection_reason": "반려 시 반려 사유가 필요합니다."})
        if self.status == self.Status.COMPLETED and not self.completed_at:
            raise ValidationError({"completed_at": "완료 상태에는 완료일이 필요합니다."})

class CAPAApproval(models.Model):
    class Decision(models.TextChoices):
        REVIEW = "REVIEW", "검토"
        APPROVE = "APPROVE", "승인"
        REJECT = "REJECT", "반려"

    capa = models.ForeignKey(CAPA, on_delete=models.CASCADE, related_name="approvals")
    decision = models.CharField(max_length=10, choices=Decision.choices)
    approver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="capa_approvals")
    comment = models.TextField(blank=True)
    decided_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        if self.approver_id == self.capa.created_by_id and self.decision == self.Decision.APPROVE:
            raise ValidationError("CAPA 작성자는 본인이 작성한 CAPA를 최종 승인할 수 없습니다.")
        if self.decision == self.Decision.REJECT and not self.comment.strip():
            raise ValidationError({"comment": "반려 의견이 필요합니다."})

class CAPAEffectivenessEvaluation(models.Model):
    class Result(models.TextChoices): EFFECTIVE="EFFECTIVE","효과 있음"; PARTIAL="PARTIAL","부분 효과"; INEFFECTIVE="INEFFECTIVE","효과 없음"
    capa=models.ForeignKey(CAPA,on_delete=models.PROTECT,related_name="effectiveness_checks")
    scheduled_date=models.DateField(); evaluator=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="capa_effectiveness_checks")
    method=models.TextField(); result=models.CharField(max_length=12,choices=Result.choices,blank=True); evidence=models.TextField(blank=True); evaluated_at=models.DateTimeField(null=True,blank=True)
    follow_up_capa=models.ForeignKey(CAPA,on_delete=models.PROTECT,null=True,blank=True,related_name="source_effectiveness_checks")
    reopen_investigation=models.BooleanField(default=False); created_at=models.DateTimeField(auto_now_add=True)
    @property
    def is_complete(self): return bool(self.result and self.evaluated_at)
    def clean(self):
        if self.result==self.Result.INEFFECTIVE and not (self.follow_up_capa_id or self.reopen_investigation): raise ValidationError("효과 없음이면 추가 CAPA 또는 재조사가 필요합니다.")

class SignalDetectionRule(models.Model):
    name=models.CharField(max_length=120,unique=True); window_days=models.PositiveIntegerField(default=30); threshold=models.PositiveIntegerField(default=3); is_active=models.BooleanField(default=True); created_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)

class SafetySignal(models.Model):
    class Status(models.TextChoices): CANDIDATE="CANDIDATE","검토 후보"; CONFIRMED="CONFIRMED","확정"; DISMISSED="DISMISSED","해제"
    rule=models.ForeignKey(SignalDetectionRule,on_delete=models.PROTECT,related_name="signals"); device=models.ForeignKey(MedicalDevice,on_delete=models.PROTECT,related_name="safety_signals"); lot=models.ForeignKey(ProductionLot,on_delete=models.PROTECT,null=True,blank=True,related_name="safety_signals"); event_type=models.CharField(max_length=100); count_30d=models.PositiveIntegerField(default=0); count_90d=models.PositiveIntegerField(default=0); count_365d=models.PositiveIntegerField(default=0); status=models.CharField(max_length=12,choices=Status.choices,default=Status.CANDIDATE); detected_at=models.DateTimeField(auto_now=True); reviewed_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,null=True,blank=True,related_name="signals_reviewed")
    class Meta: constraints=[models.UniqueConstraint(fields=["rule","device","lot","event_type"],name="uq_signal_rule_scope")]

def deadline_state(due_date, today=None):
    today = today or timezone.localdate()
    days = (due_date - today).days
    if days < 0: return "OVERDUE"
    if days == 0: return "TODAY"
    if days <= 3: return "DUE_3"
    if days <= 7: return "DUE_7"
    return "NORMAL"

class InAppNotification(models.Model):
    class Milestone(models.TextChoices):
        PRIORITY="PRIORITY","우선 검토"
        DUE_7="DUE_7","마감 7일 이내"
        DUE_3="DUE_3","마감 3일 이내"
        TODAY="TODAY","오늘 마감"
        OVERDUE="OVERDUE","기한 초과"
    recipient=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name="pms_notifications")
    task_type=models.CharField(max_length=20,choices=[("INVESTIGATION","조사"),("CAPA","CAPA"),("APPROVAL","승인"),("HIGH_RISK","고위험 사례"),("RECALL_REVIEW","리콜 검토")])
    object_id=models.PositiveBigIntegerField()
    milestone=models.CharField(max_length=12,choices=Milestone.choices)
    title=models.CharField(max_length=200)
    due_date=models.DateField()
    is_read=models.BooleanField(default=False)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=["recipient","task_type","object_id","milestone"],name="uq_pms_notification_milestone")]
        ordering=["is_read","due_date","-created_at"]

class CaseAttachment(models.Model):
    case = models.ForeignKey(IncidentCase, on_delete=models.CASCADE, related_name="attachments")
    investigation = models.ForeignKey(Investigation, on_delete=models.CASCADE, null=True, blank=True, related_name="attachments")
    file = models.FileField(upload_to=case_upload_path, validators=[FileExtensionValidator(ALLOWED_EXTENSIONS), validate_secure_file])
    original_name = models.CharField(max_length=255, editable=False)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.original_name and self.file:
            self.original_name = os.path.basename(self.file.name)
        super().save(*args, **kwargs)

class PMSReport(models.Model):
    class Type(models.TextChoices): INCIDENT="INCIDENT","이상사례 보고서"; CAPA="CAPA","CAPA 보고서"; RECALL_REVIEW="RECALL_REVIEW","리콜 검토 보고서"
    class Format(models.TextChoices):
        DOCX = "DOCX", "DOCX"
        PDF = "PDF", "PDF"
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "초안"
        FINAL = "FINAL", "최종"

    case = models.ForeignKey(IncidentCase, on_delete=models.PROTECT, related_name="reports")
    report_type=models.CharField(max_length=20,choices=Type.choices,default=Type.INCIDENT)
    report_number = models.CharField(max_length=60, unique=True)
    version = models.PositiveIntegerField()
    format = models.CharField(max_length=5, choices=Format.choices)
    document_status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    file = models.FileField(upload_to=report_upload_path)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="pms_reports_created")
    reviewer=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,null=True,blank=True,related_name="pms_reports_reviewed")
    approver=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,null=True,blank=True,related_name="pms_reports_approved")
    snapshot=models.JSONField(default=dict); revision_history=models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["case", "report_type", "version", "format"], name="uq_pms_report_type_version_format")]
        ordering = ["-version", "format"]
