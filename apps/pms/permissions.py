from rest_framework.permissions import BasePermission, SAFE_METHODS

class PMSRolePermission(BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return request.user.role in {"STAFF", "ANALYST", "RA_QA", "ADMIN"}
        basename = getattr(view, "basename", "")
        if basename == "pms-ai-result":
            return request.user.role in {"ANALYST", "RA_QA", "ADMIN"}
        if basename in {"pms-risk", "pms-investigation", "pms-capa"}:
            return request.user.role in {"RA_QA", "ANALYST", "ADMIN"}
        return request.user.role in {"STAFF", "RA_QA", "ADMIN"}
