from django.conf import settings
from django.db import models
class AuditLog(models.Model):
    class Action(models.TextChoices): CREATE="CREATE","Create"; UPDATE="UPDATE","Update"; DELETE="DELETE","Delete"; APPROVE="APPROVE","Approve"; DOWNLOAD="DOWNLOAD","Download"; GENERATE="GENERATE","Generate"
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.SET_NULL,null=True,blank=True); action=models.CharField(max_length=20,choices=Action.choices); resource_type=models.CharField(max_length=100); resource_id=models.CharField(max_length=100,blank=True); before=models.JSONField(default=dict,blank=True); after=models.JSONField(default=dict,blank=True); ip_address=models.GenericIPAddressField(null=True,blank=True); created_at=models.DateTimeField(auto_now_add=True)
    class Meta: ordering=["-created_at"]
    def save(self,*args,**kwargs):
        if self.pk: raise ValidationError("감사 로그는 수정할 수 없습니다.")
        super().save(*args,**kwargs)
    def delete(self,*args,**kwargs): raise ValidationError("감사 로그는 삭제할 수 없습니다.")
from django.core.exceptions import ValidationError
