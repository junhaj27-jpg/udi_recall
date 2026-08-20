from django.contrib.auth.models import AbstractUser
from django.db import models
class User(AbstractUser):
    class Role(models.TextChoices): STAFF="STAFF","Staff"; ANALYST="ANALYST","Analyst"; RA_QA="RA_QA","RA/QA"; ADMIN="ADMIN","Admin"
    role=models.CharField(max_length=10,choices=Role.choices,default=Role.STAFF)
    def save(self,*args,**kwargs):
        self.is_staff=self.is_staff or self.role==self.Role.ADMIN
        super().save(*args,**kwargs)
