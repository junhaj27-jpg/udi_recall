from django.contrib import admin
from apps.accounts.models import User
from apps.devices.models import Manufacturer,MedicalDevice,DeviceIdentifier,ProductionLot,SerialNumber
from apps.organizations.models import CustomerOrganization
from apps.shipments.models import Shipment,ShipmentItem
from apps.recalls.models import Recall,RecallScope,RecallTarget,RecallAction,EffectivenessCheck,Attachment,Approval
from apps.audits.models import AuditLog
from apps.pms.models import IncidentCase,AIAnalysisResult,RiskAssessment,Investigation,CAPA,CAPAApproval,CaseAttachment,PMSReport
for model in [User,Manufacturer,MedicalDevice,DeviceIdentifier,ProductionLot,SerialNumber,CustomerOrganization,Shipment,ShipmentItem,Recall,RecallScope,RecallTarget,RecallAction,EffectivenessCheck,Attachment,Approval,IncidentCase,AIAnalysisResult,RiskAssessment,Investigation,CAPA,CAPAApproval,CaseAttachment,PMSReport]:admin.site.register(model)
@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display=("created_at","actor","action","resource_type","resource_id")
    def has_add_permission(self,request):return False
    def has_change_permission(self,request,obj=None):return False
    def has_delete_permission(self,request,obj=None):return False
