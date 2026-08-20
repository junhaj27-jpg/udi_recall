DISCLAIMER_AI = "본 분석 결과는 의료진의 진단을 대체하지 않으며, 연구 및 업무지원을 위한 참고정보입니다."
DISCLAIMER_REGULATORY = "본 보고서는 실제 규제 준수를 자동 보장하지 않으며 제출 전 RA/QA 담당자의 최종 검토가 필요합니다."

def report_context(case):
    risk = getattr(case, "risk_assessment", None)
    investigation = getattr(case, "investigation", None)
    return {
        "case": case,
        "risk": risk,
        "investigation": investigation,
        "ai_results": case.ai_results.select_related("reviewer").all(),
        "capas": case.capas.select_related("assignee", "created_by").prefetch_related("approvals__approver"),
        "ai_disclaimer": DISCLAIMER_AI,
        "regulatory_disclaimer": DISCLAIMER_REGULATORY,
    }
