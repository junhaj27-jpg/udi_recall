from django import forms
from django.utils import timezone
from .models import AIAnalysisResult, CAPA, CaseAttachment, IncidentCase, Investigation, RiskAssessment

class StyledModelForm(forms.ModelForm):
    required_css_class = "required-field"
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-select" if isinstance(field.widget, forms.Select) else "form-control")
            if field.required: field.label_suffix = " *"

class IncidentCaseForm(StyledModelForm):
    class Meta:
        model = IncidentCase
        fields = ["occurred_at", "received_at", "device", "lot", "serial", "description", "patient_pseudonym"]
        labels = {"occurred_at":"발생일시","received_at":"접수일시","device":"의료기기","lot":"LOT","serial":"시리얼번호","description":"사건 내용","patient_pseudonym":"환자 비식별 ID"}
        help_texts = {"patient_pseudonym":"이름·주민번호·진료번호 대신 내부 비식별 ID만 입력하세요."}
        widgets = {"occurred_at":forms.DateTimeInput(attrs={"type":"datetime-local"}),"received_at":forms.DateTimeInput(attrs={"type":"datetime-local"}),"description":forms.Textarea(attrs={"rows":5})}

class RiskAssessmentForm(StyledModelForm):
    class Meta:
        model = RiskAssessment
        fields = ["severity", "probability", "rationale"]
        labels = {"severity":"심각도 (1~5)","probability":"발생가능성 (1~5)","rationale":"평가 근거"}
        widgets = {"severity":forms.NumberInput(attrs={"min":1,"max":5}),"probability":forms.NumberInput(attrs={"min":1,"max":5}),"rationale":forms.Textarea(attrs={"rows":4})}

class InvestigationForm(StyledModelForm):
    mark_complete = forms.BooleanField(label="조사 완료", required=False)
    why1 = forms.CharField(label="Why 1", required=False)
    why2 = forms.CharField(label="Why 2", required=False)
    why3 = forms.CharField(label="Why 3", required=False)
    why4 = forms.CharField(label="Why 4", required=False)
    why5 = forms.CharField(label="Why 5", required=False)
    class Meta:
        model = Investigation
        fields = ["investigator", "due_date", "method", "investigation_detail", "root_cause", "evidence_summary"]
        labels = {"investigator":"조사 담당자","due_date":"조사 처리기한","method":"원인분석 방법","investigation_detail":"조사 내용","root_cause":"근본원인","evidence_summary":"증거 요약"}
        widgets = {"due_date":forms.DateInput(attrs={"type":"date"}),"investigation_detail":forms.Textarea(attrs={"rows":5}),"root_cause":forms.Textarea(attrs={"rows":3}),"evidence_summary":forms.Textarea(attrs={"rows":3})}
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        if self.instance and self.instance.pk:
            self.fields["mark_complete"].initial=self.instance.is_complete
            for i in range(1,6): self.fields[f"why{i}"].initial=self.instance.analysis_data.get(f"why{i}","")
    def save(self,commit=True):
        obj=super().save(commit=False)
        obj.analysis_data={f"why{i}":self.cleaned_data.get(f"why{i}","") for i in range(1,6) if self.cleaned_data.get(f"why{i}")}
        obj.completed_at=timezone.now() if self.cleaned_data.get("mark_complete") else None
        if commit: obj.save()
        return obj

class CAPAForm(StyledModelForm):
    class Meta:
        model = CAPA
        fields = ["action_type", "assignee", "due_date", "action_detail", "effectiveness_evaluation"]
        labels = {"action_type":"조치 구분","assignee":"담당자","due_date":"처리기한","action_detail":"조치 내용","effectiveness_evaluation":"효과성 평가"}
        widgets = {"due_date":forms.DateInput(attrs={"type":"date"}),"action_detail":forms.Textarea(attrs={"rows":4}),"effectiveness_evaluation":forms.Textarea(attrs={"rows":3})}

class AIResultForm(StyledModelForm):
    class Meta:
        model = AIAnalysisResult
        fields = ["model_name","model_version","executed_at","input_data_type","prediction","confidence","status","lesion_volume_mm3","change_rate_percent","mask_file_path"]
        labels = {"model_name":"분석 모델명","model_version":"모델 버전","executed_at":"실행일시","input_data_type":"입력 데이터 종류","prediction":"외부 분석 결과(JSON)","confidence":"신뢰도(0~1)","status":"연동 상태","lesion_volume_mm3":"병변 부피(mm³)","change_rate_percent":"변화율(%)","mask_file_path":"마스크 파일 경로"}
        widgets = {"executed_at":forms.DateTimeInput(attrs={"type":"datetime-local"}),"prediction":forms.Textarea(attrs={"rows":4})}

class AttachmentForm(StyledModelForm):
    class Meta:
        model = CaseAttachment
        fields = ["file"]
        labels = {"file":"증거자료 첨부"}

class DecisionForm(forms.Form):
    comment = forms.CharField(label="승인/반려 의견", required=False, widget=forms.Textarea(attrs={"class":"form-control","rows":3}))

class TransitionForm(forms.Form):
    new_status = forms.ChoiceField(label="다음 업무 단계", choices=IncidentCase.Status.choices, widget=forms.Select(attrs={"class":"form-select"}))

class IncidentImportForm(forms.Form):
    file=forms.FileField(label="CSV 또는 XLSX 파일",widget=forms.FileInput(attrs={"class":"form-control","accept":".csv,.xlsx"}))
