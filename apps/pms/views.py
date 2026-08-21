from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.db.models.functions import TruncMonth
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from apps.audits.models import AuditLog
from .forms import AIResultForm,AttachmentForm,CAPAForm,DecisionForm,IncidentCaseForm,IncidentImportForm,InvestigationForm,RiskAssessmentForm,TransitionForm
from .models import CAPA, CaseAttachment, IncidentCase, InAppNotification, PMSReport, RiskAssessment
from .notifications import generate_deadline_notifications
from .reports import generate_pms_reports
from .services import audit,complete_capa,decide_capa,request_capa_review,transition_case
from .spreadsheets import export_workbook,import_incidents

@login_required
def pms_dashboard(request):
    generate_deadline_notifications()
    cases = IncidentCase.objects.select_related("device", "risk_assessment")
    today = timezone.localdate()
    context = {
        "new_cases": cases.filter(status=IncidentCase.Status.RECEIVED).count(),
        "open_cases": cases.exclude(status=IncidentCase.Status.CLOSED).count(),
        "high_risk_cases": cases.filter(risk_assessment__grade__in=["HIGH", "CRITICAL"]).count(),
        "overdue_capas": CAPA.objects.filter(due_date__lt=today).exclude(status__in=[CAPA.Status.APPROVED, CAPA.Status.COMPLETED]).count(),
        "reported_cases": cases.filter(status=IncidentCase.Status.REPORTED).count(),
        "pending_approvals": CAPA.objects.filter(status=CAPA.Status.REVIEW_REQUESTED).count(),
        "recent_cases": cases[:8],
        "pending_capas": CAPA.objects.filter(status=CAPA.Status.REVIEW_REQUESTED).select_related("case", "assignee")[:8],
        "my_notifications": InAppNotification.objects.filter(recipient=request.user, is_read=False)[:10],
        "my_investigations": request.user.investigations.filter(completed_at__isnull=True).select_related("case")[:10],
        "my_capas": request.user.capas_assigned.exclude(status=CAPA.Status.COMPLETED).select_related("case")[:10],
        "risk_data": list(cases.values("risk_assessment__grade").annotate(count=Count("id")).order_by("risk_assessment__grade")),
        "monthly_data": [{"month": row["month"].strftime("%Y-%m"), "count": row["count"]} for row in cases.annotate(month=TruncMonth("received_at")).values("month").annotate(count=Count("id")).order_by("month")[:12]],
    }
    return render(request, "pms/dashboard_v2.html", context)

@login_required
def case_list(request):
    cases = IncidentCase.objects.select_related("device", "lot", "serial", "risk_assessment", "investigation").prefetch_related("capas")
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    risk = request.GET.get("risk", "").strip()
    if query:
        cases = cases.filter(Q(case_number__icontains=query) | Q(device__name__icontains=query) | Q(device__identifiers__udi_di__icontains=query) | Q(lot__lot_number__icontains=query) | Q(serial__serial_number__icontains=query) | Q(investigation__investigator__username__icontains=query) | Q(capas__assignee__username__icontains=query)).distinct()
    if status:
        cases = cases.filter(status=status)
    if risk:
        cases = cases.filter(risk_assessment__grade=risk)
    if request.GET.get("severity"): cases=cases.filter(risk_assessment__severity=request.GET["severity"])
    if request.GET.get("probability"): cases=cases.filter(risk_assessment__probability=request.GET["probability"])
    page=Paginator(cases,20).get_page(request.GET.get("page"))
    return render(request, "pms/case_list.html", {"cases": page, "page_obj":page, "query": query, "status_filter": status, "risk_filter": risk, "statuses": IncidentCase.Status.choices})

@login_required
def risk_matrix(request):
    counts={(r["severity"],r["probability"]):r["count"] for r in RiskAssessment.objects.values("severity","probability").annotate(count=Count("id"))}; rows=[]
    for severity in range(5,0,-1):
        rows.append([{"severity":severity,"probability":p,"score":severity*p,"grade":RiskAssessment.grade_for_score(severity*p),"count":counts.get((severity,p),0)} for p in range(1,6)])
    return render(request,"pms/risk_matrix.html",{"matrix_rows":rows})

@login_required
def notification_center(request):
    generate_deadline_notifications(); return render(request,"pms/notifications.html",{"notifications":request.user.pms_notifications.all()[:100]})

@login_required
def notification_read(request,pk=None):
    if request.method!="POST": raise Http404
    qs=request.user.pms_notifications.all()
    if pk is not None: qs=qs.filter(pk=pk)
    qs.update(is_read=True); return redirect("pms-notifications")

@login_required
def incident_import_view(request):
    if request.user.role not in {"RA_QA","ADMIN"}: raise Http404
    form=IncidentImportForm(request.POST or None,request.FILES or None);results=None
    if request.method=="POST" and form.is_valid():
        try:
            results=import_incidents(form.cleaned_data["file"],request.user)
            audit(request.user,"CREATE","IncidentImport","",after={"success":sum(r["success"] for r in results),"errors":sum(not r["success"] for r in results)})
        except ValueError as exc: form.add_error("file",str(exc))
    return render(request,"pms/import.html",{"form":form,"results":results})

@login_required
def incident_export_view(request):
    if request.user.role not in {"RA_QA","ADMIN"}: raise Http404
    audit(request.user,"DOWNLOAD","IncidentExport","",after={"format":"XLSX"})
    response=HttpResponse(export_workbook(),content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"]='attachment; filename="pms_export.xlsx"'
    return response

@login_required
def case_create(request):
    if request.user.role not in {"STAFF", "RA_QA", "ADMIN"}:
        raise Http404
    form = IncidentCaseForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        case = form.save(commit=False)
        case.created_by = request.user
        case.full_clean()
        case.save()
        audit(request.user, "CREATE", "IncidentCase", case.pk, after={"case_number": case.case_number, "status": case.status})
        messages.success(request, "이상사례가 등록되었습니다.")
        return redirect("pms-case-detail", pk=case.pk)
    return render(request, "pms/case_form.html", {"form": form})

@login_required
def case_detail(request, pk):
    case = get_object_or_404(IncidentCase.objects.select_related("device", "lot", "serial", "created_by", "risk_assessment", "investigation").prefetch_related("ai_results__reviewer", "capas__approvals__approver", "reports"), pk=pk)
    return render(request, "pms/case_detail.html", {"case": case, "case_statuses": IncidentCase.Status.choices})

def _workflow_form(request, case, form_class, instance, title, allowed_roles, on_save):
    if request.user.role not in allowed_roles: raise Http404
    form=form_class(request.POST or None,request.FILES or None,instance=instance)
    if request.method=="POST" and form.is_valid():
        obj=form.save(commit=False);on_save(obj);obj.full_clean();obj.save()
        audit(request.user,"UPDATE" if instance else "CREATE",obj.__class__.__name__,obj.pk,after={"case":case.pk,"status":getattr(obj,"status",None),"due_date":str(getattr(obj,"due_date",""))})
        messages.success(request,f"{title} 저장이 완료되었습니다.")
        return redirect("pms-case-detail",pk=case.pk)
    return render(request,"pms/workflow_form.html",{"case":case,"form":form,"title":title})

@login_required
def risk_edit(request,pk):
    case=get_object_or_404(IncidentCase,pk=pk);instance=getattr(case,"risk_assessment",None)
    return _workflow_form(request,case,RiskAssessmentForm,instance,"위험평가",{"RA_QA","ADMIN"},lambda obj:(setattr(obj,"case",case),setattr(obj,"assessed_by",request.user)))

@login_required
def investigation_edit(request,pk):
    case=get_object_or_404(IncidentCase,pk=pk);instance=getattr(case,"investigation",None)
    return _workflow_form(request,case,InvestigationForm,instance,"조사 및 5 Why",{"ANALYST","RA_QA","ADMIN"},lambda obj:setattr(obj,"case",case))

@login_required
def capa_create(request,pk):
    case=get_object_or_404(IncidentCase,pk=pk)
    return _workflow_form(request,case,CAPAForm,None,"CAPA 등록",{"RA_QA","ADMIN"},lambda obj:(setattr(obj,"case",case),setattr(obj,"created_by",request.user)))

@login_required
def ai_result_create(request,pk):
    case=get_object_or_404(IncidentCase,pk=pk)
    return _workflow_form(request,case,AIResultForm,None,"외부 AI 분석 결과",{"ANALYST","RA_QA","ADMIN"},lambda obj:(setattr(obj,"case",case),setattr(obj,"created_by",request.user)))

@login_required
def attachment_upload(request,pk):
    case=get_object_or_404(IncidentCase,pk=pk)
    if request.user.role not in {"ANALYST","RA_QA","ADMIN"}:raise Http404
    form=AttachmentForm(request.POST or None,request.FILES or None)
    if request.method=="POST" and form.is_valid():
        obj=form.save(commit=False);obj.case=case;obj.investigation=getattr(case,"investigation",None);obj.uploaded_by=request.user;obj.full_clean();obj.save();audit(request.user,"CREATE","CaseAttachment",obj.pk,after={"case":case.pk,"original_name":obj.original_name});messages.success(request,"증거자료가 첨부되었습니다.");return redirect("pms-case-detail",pk=pk)
    return render(request,"pms/workflow_form.html",{"case":case,"form":form,"title":"증거자료 첨부"})

@login_required
def transition_case_view(request,pk):
    if request.method!="POST":raise Http404
    form=TransitionForm(request.POST)
    if form.is_valid():
        try:transition_case(pk,form.cleaned_data["new_status"],request.user);messages.success(request,"업무 단계가 변경되었습니다.")
        except ValidationError as exc:messages.error(request,"; ".join(exc.messages))
    return redirect("pms-case-detail",pk=pk)

@login_required
def capa_review_request_view(request,pk):
    capa=get_object_or_404(CAPA,pk=pk)
    if request.method!="POST":raise Http404
    try:request_capa_review(pk,request.user);messages.success(request,"CAPA 검토를 요청했습니다.")
    except ValidationError as exc:messages.error(request,"; ".join(exc.messages))
    return redirect("pms-case-detail",pk=capa.case_id)

@login_required
def capa_decision_view(request,pk,decision):
    capa=get_object_or_404(CAPA,pk=pk)
    if request.method!="POST":raise Http404
    form=DecisionForm(request.POST)
    if form.is_valid():
        try:decide_capa(pk,request.user,decision=="approve",form.cleaned_data["comment"]);messages.success(request,"CAPA 결정이 저장되었습니다.")
        except ValidationError as exc:messages.error(request,"; ".join(exc.messages))
    return redirect("pms-case-detail",pk=capa.case_id)

@login_required
def capa_complete_view(request,pk):
    capa=get_object_or_404(CAPA,pk=pk)
    if request.method!="POST":raise Http404
    try:complete_capa(pk,request.user,request.POST.get("effectiveness_evaluation", ""));messages.success(request,"CAPA가 완료 처리되었습니다.")
    except ValidationError as exc:messages.error(request,"; ".join(exc.messages))
    return redirect("pms-case-detail",pk=capa.case_id)

@login_required
def generate_reports_view(request, pk):
    if request.method != "POST" or request.user.role not in {"RA_QA", "ADMIN"}:
        raise Http404
    try:
        reports = generate_pms_reports(pk, request.user)
        messages.success(request, f"PMS 보고서 버전 {reports[0].version}이 생성되었습니다.")
    except ValidationError as exc:
        messages.error(request, "; ".join(exc.messages))
    return redirect("pms-case-detail", pk=pk)

@login_required
def download_report(request, pk):
    report = get_object_or_404(PMSReport.objects.select_related("case"), pk=pk)
    if request.user.role not in {"RA_QA", "ADMIN"}:
        raise Http404
    AuditLog.objects.create(actor=request.user, action="DOWNLOAD", resource_type="PMSReport", resource_id=str(report.pk), after={"report_number": report.report_number, "version": report.version, "format": report.format})
    extension = report.format.lower()
    return FileResponse(report.file.open("rb"), as_attachment=True, filename=f"{report.report_number}.{extension}")
