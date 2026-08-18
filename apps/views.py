from django.contrib.auth.decorators import login_required
from django.db.models import Sum,Q,Count
from django.http import FileResponse,Http404
from django.shortcuts import get_object_or_404,render
from django.utils import timezone
from apps.audits.models import AuditLog
from apps.devices.models import MedicalDevice
from apps.shipments.models import Shipment,ShipmentItem
from apps.recalls.models import Recall,RecallTarget,RecallAction,Attachment

@login_required
def dashboard(request):
    active=Recall.objects.exclude(status__in=["CLOSED","DRAFT"])
    targets=RecallTarget.objects.filter(recall__in=active)
    expected=targets.aggregate(v=Sum("expected_quantity"))["v"] or 0
    recovered=RecallAction.objects.filter(target__in=targets).aggregate(v=Sum("recovered_quantity"))["v"] or 0
    ctx={"active_count":active.count(),"target_count":targets.count(),"recovery_rate":round(recovered*100/expected,1) if expected else 0,"unrecovered":max(0,expected-recovered),"overdue":RecallAction.objects.filter(target__recall__due_date__lt=timezone.localdate(),outcome="PENDING").count(),"risk_data":list(Recall.objects.values("risk_class").annotate(count=Count("id")))}
    return render(request,"dashboard.html",ctx)
@login_required
def device_list(request):
    return render(request,"devices/list.html",{"devices":MedicalDevice.objects.select_related("manufacturer").prefetch_related("identifiers")})
@login_required
def shipment_list(request):
    return render(request,"shipments/list.html",{"shipments":Shipment.objects.select_related("organization").prefetch_related("items")})
@login_required
def recall_list(request):
    return render(request,"recalls/list.html",{"recalls":Recall.objects.select_related("created_by")})
@login_required
def recall_detail(request,pk):
    return render(request,"recalls/detail.html",{"recall":get_object_or_404(Recall.objects.prefetch_related("targets__organization","targets__actions","checks","approvals"),pk=pk)})
@login_required
def trace_search(request):
    query=request.GET.get("q","").strip(); items=ShipmentItem.objects.none()
    if query:
        items=ShipmentItem.objects.select_related("shipment__organization","device_identifier","lot","serial").filter(Q(device_identifier__udi_di__icontains=query)|Q(lot__lot_number__icontains=query)|Q(serial__serial_number__icontains=query)|Q(shipment__organization__name__icontains=query)).distinct()
    return render(request,"trace.html",{"query":query,"items":items})
@login_required
def download_attachment(request,pk):
    obj=get_object_or_404(Attachment,pk=pk)
    if request.user.role not in {"STAFF","RA_QA","ADMIN"}: raise Http404
    AuditLog.objects.create(actor=request.user,action="DOWNLOAD",resource_type="Attachment",resource_id=str(obj.pk),after={"name":obj.original_name})
    return FileResponse(obj.file.open("rb"),as_attachment=True,filename=obj.original_name)
