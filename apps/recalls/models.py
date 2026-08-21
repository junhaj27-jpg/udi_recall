import os, uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.db.models import Sum
from apps.devices.models import DeviceIdentifier, ProductionLot
from apps.organizations.models import CustomerOrganization
from apps.shipments.models import ShipmentItem

class Recall(models.Model):
    class Risk(models.TextChoices): I="I","Class I"; II="II","Class II"; III="III","Class III"
    class Status(models.TextChoices): DRAFT="DRAFT","Draft"; REVIEW="REVIEW","검토"; PENDING_APPROVAL="PENDING_APPROVAL","승인대기"; APPROVED="APPROVED","Approved"; IN_PROGRESS="IN_PROGRESS","진행"; COMPLETED="COMPLETED","완료"; CLOSED="CLOSED","종료"
    class Submission(models.TextChoices): NOT_SUBMITTED="NOT_SUBMITTED","미제출"; MOCK_READY="MOCK_READY","모의 제출 준비"; MOCK_SUBMITTED="MOCK_SUBMITTED","모의 제출 완료"
    title=models.CharField(max_length=250); reason=models.TextField(); risk_class=models.CharField(max_length=3,choices=Risk.choices); status=models.CharField(max_length=20,choices=Status.choices,default=Status.DRAFT); submission_status=models.CharField(max_length=20,choices=Submission.choices,default=Submission.NOT_SUBMITTED); start_date=models.DateField(null=True,blank=True); end_date=models.DateField(null=True,blank=True); action_plan=models.TextField(blank=True); due_date=models.DateField(null=True,blank=True); created_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="recalls_created"); source_case=models.ForeignKey("pms.IncidentCase",on_delete=models.PROTECT,null=True,blank=True,related_name="recall_reviews"); source_signal=models.ForeignKey("pms.SafetySignal",on_delete=models.PROTECT,null=True,blank=True,related_name="recall_reviews"); created_at=models.DateTimeField(auto_now_add=True); updated_at=models.DateTimeField(auto_now=True); version=models.PositiveIntegerField(default=1)
    @property
    def expected_quantity(self): return self.targets.aggregate(v=Sum("expected_quantity"))["v"] or 0
    @property
    def recovered_quantity(self): return self.targets.aggregate(v=Sum("actions__recovered_quantity"))["v"] or 0
    @property
    def unrecovered_quantity(self): return max(0,self.expected_quantity-self.recovered_quantity)
class RecallScope(models.Model):
    recall=models.OneToOneField(Recall,on_delete=models.CASCADE,related_name="scope"); udi=models.ForeignKey(DeviceIdentifier,on_delete=models.PROTECT,null=True,blank=True); lot=models.ForeignKey(ProductionLot,on_delete=models.PROTECT,null=True,blank=True); serial_from=models.CharField(max_length=120,blank=True); serial_to=models.CharField(max_length=120,blank=True); manufactured_from=models.DateField(null=True,blank=True); manufactured_to=models.DateField(null=True,blank=True); organization=models.ForeignKey(CustomerOrganization,on_delete=models.PROTECT,null=True,blank=True)
    def clean(self):
        if not any([self.udi_id,self.lot_id,self.serial_from,self.serial_to,self.manufactured_from,self.manufactured_to,self.organization_id]): raise ValidationError("하나 이상의 리콜 범위 조건이 필요합니다.")
        if bool(self.serial_from) != bool(self.serial_to): raise ValidationError("시리얼 범위의 시작과 끝을 모두 입력하세요.")
class RecallTarget(models.Model):
    recall=models.ForeignKey(Recall,on_delete=models.CASCADE,related_name="targets"); shipment_item=models.ForeignKey(ShipmentItem,on_delete=models.PROTECT,related_name="recall_targets"); organization=models.ForeignKey(CustomerOrganization,on_delete=models.PROTECT); expected_quantity=models.PositiveIntegerField()
    class Meta: constraints=[models.UniqueConstraint(fields=["recall","shipment_item"],name="uq_recall_shipment_item")]
class RecallAction(models.Model):
    class Method(models.TextChoices): PHONE="PHONE","Phone"; EMAIL="EMAIL","Email"; VISIT="VISIT","Visit"; LETTER="LETTER","Letter"
    class Outcome(models.TextChoices): PENDING="PENDING","Pending"; RECOVERED="RECOVERED","Recovered"; REPLACED="REPLACED","Replaced"; FIELD_FIXED="FIELD_FIXED","Field fixed"; DESTROYED="DESTROYED","Destroyed"
    target=models.ForeignKey(RecallTarget,on_delete=models.CASCADE,related_name="actions"); contacted_at=models.DateTimeField(null=True,blank=True); contact_method=models.CharField(max_length=20,choices=Method.choices,blank=True); outcome=models.CharField(max_length=20,choices=Outcome.choices,default=Outcome.PENDING); recovered_quantity=models.PositiveIntegerField(default=0); assignee=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT); completed_at=models.DateTimeField(null=True,blank=True); notes=models.TextField(blank=True)
    def clean(self):
        existing=self.target.actions.exclude(pk=self.pk).aggregate(v=Sum("recovered_quantity"))["v"] or 0
        if existing+self.recovered_quantity > self.target.expected_quantity: raise ValidationError({"recovered_quantity":"예상 회수량을 초과할 수 없습니다."})
class EffectivenessCheck(models.Model):
    recall=models.ForeignKey(Recall,on_delete=models.CASCADE,related_name="checks"); organization=models.ForeignKey(CustomerOrganization,on_delete=models.PROTECT); is_sample=models.BooleanField(default=True); contacted=models.BooleanField(default=False); action_confirmed=models.BooleanField(default=False); result=models.TextField(blank=True); follow_up=models.TextField(blank=True); checked_at=models.DateTimeField(null=True,blank=True)
    class Meta: constraints=[models.UniqueConstraint(fields=["recall","organization"],name="uq_check_recall_org")]
class Approval(models.Model):
    class Kind(models.TextChoices): REVIEW="REVIEW","Review"; APPROVAL="APPROVAL","Approval"; CLOSURE="CLOSURE","Closure"
    recall=models.ForeignKey(Recall,on_delete=models.CASCADE,related_name="approvals"); kind=models.CharField(max_length=20,choices=Kind.choices); approver=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT); comment=models.TextField(blank=True); approved_at=models.DateTimeField(auto_now_add=True)
    class Meta: constraints=[models.UniqueConstraint(fields=["recall","kind"],name="uq_recall_approval_kind")]
    def clean(self):
        if self.recall_id and self.approver_id==self.recall.created_by_id: raise ValidationError("작성자와 승인자는 달라야 합니다.")
def secure_upload_path(instance, filename):
    ext=os.path.splitext(os.path.basename(filename))[1].lower(); return f"recalls/{instance.recall_id}/{uuid.uuid4().hex}{ext}"
def validate_size(value):
    if value.size > settings.FILE_UPLOAD_MAX_MEMORY_SIZE: raise ValidationError("첨부파일 용량 제한을 초과했습니다.")
class Attachment(models.Model):
    recall=models.ForeignKey(Recall,on_delete=models.CASCADE,related_name="attachments"); action=models.ForeignKey(RecallAction,on_delete=models.CASCADE,null=True,blank=True,related_name="attachments"); file=models.FileField(upload_to=secure_upload_path,validators=[FileExtensionValidator(["pdf","docx","xlsx","csv","jpg","jpeg","png"]),validate_size]); original_name=models.CharField(max_length=255,editable=False); uploaded_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT); uploaded_at=models.DateTimeField(auto_now_add=True)
    def save(self,*args,**kwargs):
        if not self.original_name and self.file: self.original_name=os.path.basename(self.file.name)
        super().save(*args,**kwargs)
