from io import BytesIO
from django.utils import timezone
from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from apps.audits.models import AuditLog
from apps.recalls.services import effectiveness_metrics
NOTICE="규제기관 제출 전 담당자의 최종 검토가 필요하다"
def report_rows(recall):
    return [(t.organization.name,t.shipment_item.lot.lot_number,t.expected_quantity,sum(a.recovered_quantity for a in t.actions.all())) for t in recall.targets.select_related("organization","shipment_item__lot").prefetch_related("actions")]
def generate_docx(recall,actor):
    doc=Document(); doc.add_heading("의료기기 리콜 대응 보고서",0); doc.add_paragraph(f"보고서 버전: {recall.version} / 생성일: {timezone.localdate()}"); doc.add_heading("리콜 기본정보",1); doc.add_paragraph(f"제목: {recall.title}\n사유: {recall.reason}\n위해도: {recall.risk_class}\n상태: {recall.status}\n조치 계획: {recall.action_plan}"); doc.add_heading("수량 현황",1); doc.add_paragraph(f"예상 {recall.expected_quantity} / 회수 {recall.recovered_quantity} / 미회수 {recall.unrecovered_quantity}"); table=doc.add_table(rows=1,cols=4)
    for cell,value in zip(table.rows[0].cells,["기관","LOT","예상","회수"]): cell.text=value
    for row in report_rows(recall):
        for cell,value in zip(table.add_row().cells,row): cell.text=str(value)
    m=effectiveness_metrics(recall); doc.add_heading("효과성 점검",1); doc.add_paragraph(f"표본 {m['sample_count']} / 응답률 {m['response_rate']}% / 성공률 {m['success_rate']}%"); doc.add_heading("승인 이력",1)
    for a in recall.approvals.select_related("approver"): doc.add_paragraph(f"{a.kind}: {a.approver.username} / {a.approved_at}")
    doc.add_paragraph(NOTICE); out=BytesIO(); doc.save(out); out.seek(0); AuditLog.objects.create(actor=actor,action="GENERATE",resource_type="RecallReport",resource_id=str(recall.pk),after={"format":"docx","version":recall.version}); return out
def generate_pdf(recall,actor):
    out=BytesIO(); c=canvas.Canvas(out,pagesize=A4); y=800
    for line in ["Medical Device Recall Report",f"Title: {recall.title}",f"Risk: {recall.risk_class} / Status: {recall.status}",f"Expected: {recall.expected_quantity} / Recovered: {recall.recovered_quantity} / Remaining: {recall.unrecovered_quantity}",f"Generated: {timezone.localdate()} / Version: {recall.version}","Final review by the responsible person is required before regulatory submission."]:
        c.drawString(50,y,line); y-=25
    c.save(); out.seek(0); AuditLog.objects.create(actor=actor,action="GENERATE",resource_type="RecallReport",resource_id=str(recall.pk),after={"format":"pdf","version":recall.version}); return out
