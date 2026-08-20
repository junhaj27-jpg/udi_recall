from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.db.models.functions import TruncMonth
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from apps.audits.models import AuditLog
from .forms import IncidentCaseForm
from .models import CAPA, IncidentCase, PMSReport
from .reports import generate_pms_reports
from .services import audit

@login_required
def pms_dashboard(request):
    cases = IncidentCase.objects.select_related("device", "risk_assessment")
    today = timezone.localdate()
    context = {
        "total_cases": cases.count(),
        "open_cases": cases.exclude(status=IncidentCase.Status.CLOSED).count(),
        "high_risk_cases": cases.filter(risk_assessment__grade__in=["HIGH", "CRITICAL"]).count(),
        "overdue_capas": CAPA.objects.filter(due_date__lt=today).exclude(status__in=[CAPA.Status.APPROVED, CAPA.Status.COMPLETED]).count(),
        "reported_cases": cases.filter(status=IncidentCase.Status.REPORTED).count(),
        "recent_cases": cases[:8],
        "pending_capas": CAPA.objects.filter(status=CAPA.Status.REVIEW_REQUESTED).select_related("case", "assignee")[:8],
        "risk_data": list(cases.values("risk_assessment__grade").annotate(count=Count("id")).order_by("risk_assessment__grade")),
        "monthly_data": [{"month": row["month"].strftime("%Y-%m"), "count": row["count"]} for row in cases.annotate(month=TruncMonth("received_at")).values("month").annotate(count=Count("id")).order_by("month")[:12]],
    }
    return render(request, "pms/dashboard.html", context)

@login_required
def case_list(request):
    cases = IncidentCase.objects.select_related("device", "lot", "serial", "risk_assessment")
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    risk = request.GET.get("risk", "").strip()
    if query:
        cases = cases.filter(Q(case_number__icontains=query) | Q(device__name__icontains=query) | Q(lot__lot_number__icontains=query) | Q(serial__serial_number__icontains=query))
    if status:
        cases = cases.filter(status=status)
    if risk:
        cases = cases.filter(risk_assessment__grade=risk)
    return render(request, "pms/case_list.html", {"cases": cases, "query": query, "status_filter": status, "risk_filter": risk, "statuses": IncidentCase.Status.choices})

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
