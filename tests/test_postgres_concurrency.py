import pytest
from concurrent.futures import ThreadPoolExecutor
from django.db import connection,close_old_connections
from apps.recalls.models import Recall,RecallScope
from apps.recalls.services import build_targets
@pytest.mark.django_db(transaction=True)
def test_concurrent_target_generation_is_unique(data):
    if connection.vendor!="postgresql":pytest.skip("PostgreSQL 전용 동시성 테스트")
    r=Recall.objects.create(title="동시성",reason="x",risk_class="II",created_by=data["qa"]);RecallScope.objects.create(recall=r,lot=data["lot"])
    def run():close_old_connections();return build_targets(r.pk)
    with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(lambda _:run(),range(2)))
    assert r.targets.count()==1
