from celery import shared_task
@shared_task
def report_generation_requested(recall_id):
    return {"recall_id":recall_id,"status":"queued"}
