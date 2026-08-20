from django.db import transaction
from apps.accounts.models import User
from .models import CAPA, Investigation, InAppNotification, deadline_state

class NotificationChannel:
    def send(self, notification):
        raise NotImplementedError

class EmailNotificationChannel(NotificationChannel):
    def send(self, notification):
        return False

class SlackNotificationChannel(NotificationChannel):
    def send(self, notification):
        return False

@transaction.atomic
def generate_deadline_notifications():
    created=0
    tasks=[]
    for item in Investigation.objects.select_related("case","investigator").filter(completed_at__isnull=True):
        tasks.append((item.investigator,"INVESTIGATION",item.pk,item.case.case_number,item.due_date))
    for item in CAPA.objects.select_related("case","assignee").exclude(status__in=[CAPA.Status.COMPLETED]):
        if item.status==CAPA.Status.REVIEW_REQUESTED:
            for admin in User.objects.filter(role="ADMIN",is_active=True): tasks.append((admin,"APPROVAL",item.pk,item.case.case_number,item.due_date))
        else:
            tasks.append((item.assignee,"CAPA",item.pk,item.case.case_number,item.due_date))
    for recipient,task_type,object_id,case_number,due_date in tasks:
        state=deadline_state(due_date)
        if state=="NORMAL": continue
        _,was_created=InAppNotification.objects.get_or_create(recipient=recipient,task_type=task_type,object_id=object_id,milestone=state,defaults={"title":f"{case_number} {task_type} 처리기한","due_date":due_date})
        created += int(was_created)
    return created
