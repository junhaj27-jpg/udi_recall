from django.utils import timezone

def case_quality(case):
    errors=[];warnings=[]
    if case.occurred_at > case.received_at: errors.append("발생일은 접수일보다 늦을 수 없습니다.")
    if not hasattr(case,"risk_assessment"): errors.append("위험평가가 없습니다.")
    investigation=getattr(case,"investigation",None)
    if not investigation or not investigation.is_complete: errors.append("조사가 완료되지 않았습니다.")
    if not case.capas.exists(): errors.append("CAPA가 없습니다.")
    duplicate=case.__class__.objects.filter(device=case.device,lot=case.lot,occurred_at__date=case.occurred_at.date()).exclude(pk=case.pk).exists()
    if duplicate: warnings.append("동일 의료기기·LOT·발생일의 중복 가능 사례가 있습니다.")
    return {"errors":errors,"warnings":warnings,"checked_at":timezone.now()}
