from django.db import models
class CustomerOrganization(models.Model):
    class Kind(models.TextChoices): HOSPITAL="HOSPITAL","Hospital"; DISTRIBUTOR="DISTRIBUTOR","Distributor"; OTHER="OTHER","Other"
    name=models.CharField(max_length=200,unique=True); kind=models.CharField(max_length=20,choices=Kind.choices); business_number=models.CharField(max_length=30,blank=True,unique=True,null=True); address=models.CharField(max_length=300,blank=True); contact_name=models.CharField(max_length=100,blank=True); contact_phone=models.CharField(max_length=50,blank=True); contact_email=models.EmailField(blank=True)
    def __str__(self): return self.name
