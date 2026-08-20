from rest_framework import serializers, viewsets
from .models import AIAnalysisResult, CAPA, IncidentCase, Investigation, RiskAssessment
from .permissions import PMSRolePermission
from .services import audit

class ValidatingSerializer(serializers.ModelSerializer):
    def validate(self, attrs):
        values = {**({f.name: getattr(self.instance, f.name) for f in self.Meta.model._meta.fields} if self.instance else {}), **attrs}
        obj = self.Meta.model(**values)
        obj.full_clean(exclude=[f.name for f in self.Meta.model._meta.fields if f.name not in values])
        return attrs

class IncidentCaseSerializer(ValidatingSerializer):
    risk_score = serializers.IntegerField(source="risk_assessment.score", read_only=True)
    risk_grade = serializers.CharField(source="risk_assessment.grade", read_only=True)
    class Meta:
        model = IncidentCase
        fields = "__all__"
        read_only_fields = ("case_number", "created_by", "status")

class AIResultSerializer(ValidatingSerializer):
    disclaimer = serializers.SerializerMethodField()
    class Meta:
        model = AIAnalysisResult
        fields = "__all__"
        read_only_fields = ("created_by", "reviewer", "reviewed_at", "human_reviewed")
    def get_disclaimer(self, obj) -> str:
        return "본 분석 결과는 의료진의 진단을 대체하지 않으며, 연구 및 업무지원을 위한 참고정보입니다."

class RiskSerializer(ValidatingSerializer):
    class Meta:
        model = RiskAssessment
        fields = "__all__"
        read_only_fields = ("score", "grade", "assessed_by")

class InvestigationSerializer(ValidatingSerializer):
    is_complete = serializers.BooleanField(read_only=True)
    class Meta:
        model = Investigation
        fields = "__all__"
        read_only_fields = ("investigator",)

class CAPASerializer(ValidatingSerializer):
    is_overdue = serializers.BooleanField(read_only=True)
    class Meta:
        model = CAPA
        fields = "__all__"
        read_only_fields = ("created_by", "status", "rejection_reason")

class BasePMSViewSet(viewsets.ModelViewSet):
    permission_classes = [PMSRolePermission]
    def _audit_saved(self, instance, action):
        audit(self.request.user, action, instance.__class__.__name__, instance.pk, after={"status": getattr(instance, "status", None), "case": getattr(instance, "case_id", None)})
    def perform_update(self, serializer):
        self._audit_saved(serializer.save(), "UPDATE")

class IncidentCaseViewSet(BasePMSViewSet):
    queryset = IncidentCase.objects.select_related("device", "lot", "serial", "created_by", "risk_assessment")
    serializer_class = IncidentCaseSerializer
    search_fields = ["case_number", "device__name", "lot__lot_number", "serial__serial_number"]
    filterset_fields = ["status", "device", "received_at"]
    ordering_fields = ["case_number", "occurred_at", "received_at", "status"]
    def perform_create(self, serializer):
        self._audit_saved(serializer.save(created_by=self.request.user), "CREATE")

class AIResultViewSet(BasePMSViewSet):
    queryset = AIAnalysisResult.objects.select_related("case", "created_by", "reviewer").order_by("-executed_at")
    serializer_class = AIResultSerializer
    search_fields = ["case__case_number", "model_name", "model_version"]
    filterset_fields = ["case", "status", "human_reviewed"]
    ordering_fields = ["executed_at", "confidence"]
    def perform_create(self, serializer):
        self._audit_saved(serializer.save(created_by=self.request.user), "CREATE")

class RiskViewSet(BasePMSViewSet):
    queryset = RiskAssessment.objects.select_related("case", "assessed_by")
    serializer_class = RiskSerializer
    filterset_fields = ["grade", "severity", "probability"]
    def perform_create(self, serializer):
        self._audit_saved(serializer.save(assessed_by=self.request.user), "CREATE")

class InvestigationViewSet(BasePMSViewSet):
    queryset = Investigation.objects.select_related("case", "investigator")
    serializer_class = InvestigationSerializer
    filterset_fields = ["method", "case"]
    def perform_create(self, serializer):
        self._audit_saved(serializer.save(investigator=self.request.user), "CREATE")

class CAPAViewSet(BasePMSViewSet):
    queryset = CAPA.objects.select_related("case", "assignee", "created_by").order_by("due_date")
    serializer_class = CAPASerializer
    search_fields = ["case__case_number", "action_detail", "assignee__username"]
    filterset_fields = ["case", "status", "action_type", "assignee"]
    ordering_fields = ["due_date", "status", "created_at"]
    def perform_create(self, serializer):
        self._audit_saved(serializer.save(created_by=self.request.user), "CREATE")
