from io import BytesIO
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from .models import IncidentCase, PMSReport
from .report_templates import report_context
from .services import audit

def _docx_bytes(context, version):
    case = context["case"]
    document = Document()
    document.add_heading("PMS·CAPA 보고서", 0)
    document.add_paragraph(f"보고서 번호: {case.case_number}-R{version}\n생성일: {timezone.localdate()}\n버전: {version}")
    document.add_heading("이상사례", 1)
    document.add_paragraph(f"사건번호: {case.case_number}\n발생일: {case.occurred_at}\n접수일: {case.received_at}\n의료기기: {case.device}\nLOT: {case.lot or '-'}\n시리얼: {case.serial or '-'}\n내용: {case.description}")
    document.add_heading("의료 AI 분석 결과", 1)
    document.add_paragraph(context["ai_disclaimer"])
    for result in context["ai_results"]:
        document.add_paragraph(f"{result.model_name} {result.model_version} / 신뢰도 {result.confidence}\n예측: {result.prediction}\n병변 부피(mm³): {result.lesion_volume_mm3 or '-'} / 변화율(%): {result.change_rate_percent or '-'}\n사람 검토: {'완료' if result.human_reviewed else '미완료'}")
    risk = context["risk"]
    document.add_heading("위험평가", 1)
    document.add_paragraph(f"심각도 {risk.severity if risk else '-'} × 발생가능성 {risk.probability if risk else '-'} = {risk.score if risk else '-'} / 등급 {risk.grade if risk else '-'}\n근거: {risk.rationale if risk else '-'}")
    investigation = context["investigation"]
    document.add_heading("조사 및 근본원인", 1)
    document.add_paragraph(f"방법: {investigation.get_method_display() if investigation else '-'}\n조사: {investigation.investigation_detail if investigation else '-'}\n근본원인: {investigation.root_cause if investigation else '-'}\n구조화 분석: {investigation.analysis_data if investigation else '-'}")
    document.add_heading("CAPA 및 승인", 1)
    for capa in context["capas"]:
        document.add_paragraph(f"{capa.get_action_type_display()} / {capa.get_status_display()} / 담당 {capa.assignee.username} / 기한 {capa.due_date}\n조치: {capa.action_detail}\n효과성: {capa.effectiveness_evaluation or '-'}")
        for approval in capa.approvals.all():
            document.add_paragraph(f"- {approval.get_decision_display()}: {approval.approver.username}, {approval.decided_at}, 의견: {approval.comment or '-'}")
    document.add_paragraph(context["regulatory_disclaimer"])
    output = BytesIO()
    document.save(output)
    return output.getvalue()

def _pdf_bytes(context, version):
    case = context["case"]
    font = "Helvetica"
    try:
        pdfmetrics.registerFont(TTFont("Malgun", "C:/Windows/Fonts/malgun.ttf"))
        font = "Malgun"
    except Exception:
        pass
    output = BytesIO()
    pdf = canvas.Canvas(output, pagesize=A4)
    pdf.setTitle(f"PMS Report {case.case_number}")
    pdf.setFont(font, 11)
    y = 800
    lines = [
        "PMS·CAPA 보고서", f"보고서 번호: {case.case_number}-R{version}", f"생성일: {timezone.localdate()} / 버전: {version}",
        f"사건: {case.case_number} / 상태: {case.get_status_display()}", f"의료기기: {case.device}", f"내용: {case.description[:80]}",
        context["ai_disclaimer"],
    ]
    risk = context["risk"]
    if risk:
        lines.append(f"위험: {risk.severity} × {risk.probability} = {risk.score} / {risk.grade}")
    for result in context["ai_results"]:
        lines.append(f"AI: {result.model_name} {result.model_version} / 신뢰도 {result.confidence} / 사람 검토 {'완료' if result.human_reviewed else '미완료'}")
    for capa in context["capas"]:
        lines.append(f"CAPA: {capa.get_action_type_display()} / {capa.get_status_display()} / 기한 {capa.due_date}")
    lines.append(context["regulatory_disclaimer"])
    for line in lines:
        if y < 60:
            pdf.showPage(); pdf.setFont(font, 11); y = 800
        pdf.drawString(45, y, str(line)); y -= 24
    pdf.save()
    return output.getvalue()

@transaction.atomic
def generate_pms_reports(case_id, actor, document_status=PMSReport.Status.DRAFT, report_type=PMSReport.Type.INCIDENT, reviewer=None, approver=None):
    case = IncidentCase.objects.select_for_update().select_related("device", "lot", "serial").get(pk=case_id)
    next_version = (case.reports.filter(report_type=report_type).order_by("-version").values_list("version", flat=True).first() or 0) + 1
    context = report_context(case)
    snapshot={"case_number":case.case_number,"status":case.status,"event_type":case.event_type,"device":str(case.device),"lot":str(case.lot or ""),"serial":str(case.serial or ""),"risk":({"score":context["risk"].score,"grade":context["risk"].grade} if context["risk"] else None),"capas":[{"id":c.pk,"type":c.action_type,"status":c.status,"detail":c.action_detail} for c in context["capas"]],"generated_at":timezone.now().isoformat()}
    created = []
    for report_format, extension, generator in [(PMSReport.Format.DOCX, "docx", _docx_bytes), (PMSReport.Format.PDF, "pdf", _pdf_bytes)]:
        report = PMSReport(case=case, report_type=report_type, report_number=f"{case.case_number}-{report_type}-R{next_version}-{report_format}", version=next_version, format=report_format, document_status=document_status, created_by=actor, reviewer=reviewer, approver=approver, snapshot=snapshot, revision_history=[{"version":next_version,"created_at":timezone.now().isoformat(),"created_by":actor.username}])
        report.file.save(f"{case.case_number}_v{next_version}.{extension}", ContentFile(generator(context, next_version)), save=False)
        report.save()
        created.append(report)
    audit(actor, "GENERATE", "PMSReport", case.pk, after={"version": next_version, "formats": ["DOCX", "PDF"]})
    return created
