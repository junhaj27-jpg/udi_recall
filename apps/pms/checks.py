from django.conf import settings
from django.core.checks import Error, register, Tags

@register(Tags.security, deploy=True)
def production_debug_check(app_configs, **kwargs):
    if getattr(settings, "ENVIRONMENT", "development").lower() == "production" and settings.DEBUG:
        return [Error("운영 환경에서 DEBUG를 활성화할 수 없습니다.", id="pms.E001")]
    return []
