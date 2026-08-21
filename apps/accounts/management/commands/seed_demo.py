from datetime import date
from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group
from apps.accounts.models import User
from apps.devices.models import Manufacturer,MedicalDevice,DeviceIdentifier,ProductionLot,SerialNumber
from apps.organizations.models import CustomerOrganization
from apps.shipments.models import Shipment,ShipmentItem
from apps.pms.models import IncidentCase,AIAnalysisResult,RiskAssessment,Investigation,CAPA,CAPAEffectivenessEvaluation,SignalDetectionRule
from apps.pms.services import detect_safety_signals
from apps.recalls.models import Recall,RecallScope
from django.utils import timezone
from datetime import timedelta
class Command(BaseCommand):
    help="가상 데모 데이터와 역할별 계정을 생성합니다."
    def handle(self,*args,**kwargs):
        users={}
        for username,role in [("staff","STAFF"),("analyst","ANALYST"),("raqa","RA_QA"),("admin","ADMIN")]:
            group,_=Group.objects.get_or_create(name=role);u,_=User.objects.get_or_create(username=username,defaults={"role":role});u.role=role;u.set_password("DemoPass!2026");u.save();u.groups.add(group);users[role]=u
        m,_=Manufacturer.objects.get_or_create(name="가상 새빛메디컬",defaults={"country":"대한민국"});d,_=MedicalDevice.objects.get_or_create(manufacturer=m,model_name="VP-100",defaults={"name":"가상 정밀주입펌프","item_code":"DEMO-VP100"});udi,_=DeviceIdentifier.objects.get_or_create(device=d,udi_di="08800000000001");lot,_=ProductionLot.objects.get_or_create(device=d,lot_number="DEMO-LOT-2601",defaults={"manufactured_at":date(2026,1,10),"expires_at":date(2029,1,9)});serial,_=SerialNumber.objects.get_or_create(lot=lot,serial_number="DEMO-SN-0001");org,_=CustomerOrganization.objects.get_or_create(name="가상 한빛병원",defaults={"kind":"HOSPITAL"});s,_=Shipment.objects.get_or_create(shipment_number="DEMO-SHIP-001",defaults={"organization":org,"shipped_at":date(2026,2,1),"created_by":users["STAFF"]});ShipmentItem.objects.get_or_create(shipment=s,lot=lot,serial=serial,defaults={"device_identifier":udi,"quantity":1})
        case,_=IncidentCase.objects.get_or_create(case_number="PMS-DEMO-2026-001",defaults={"occurred_at":timezone.now()-timedelta(days=12),"received_at":timezone.now()-timedelta(days=11),"device":d,"lot":lot,"serial":serial,"description":"가상 AI 영상 분석에서 병변 부피 변화율이 임계치를 초과하여 검토가 요청됨","patient_pseudonym":"DEMO-PSEUDO-001","status":"PENDING_APPROVAL","created_by":users["STAFF"]})
        AIAnalysisResult.objects.get_or_create(case=case,model_name="Virtual MRI Lesion Segmentation",model_version="1.2.0",executed_at=case.received_at,defaults={"input_data_type":"MRI NIfTI","prediction":{"finding":"volume_increase","requires_review":True},"confidence":"0.9230","status":"REVIEWED","lesion_volume_mm3":"1284.400","change_rate_percent":"14.200","mask_file_path":"demo/masks/case-001.nii.gz","human_reviewed":True,"reviewer":users["ANALYST"],"reviewed_at":timezone.now(),"review_comment":"비식별 데모 영상과 마스크를 확인함","created_by":users["ANALYST"]})
        RiskAssessment.objects.get_or_create(case=case,defaults={"severity":4,"probability":3,"rationale":"성능 저하가 임상 의사결정에 영향을 줄 가능성이 있어 고위험으로 평가","assessed_by":users["RA_QA"]})
        Investigation.objects.get_or_create(case=case,defaults={"investigator":users["ANALYST"],"investigation_detail":"가상 입력 분포와 학습 데이터 분포 차이를 분석","root_cause":"특정 촬영 프로토콜의 데이터 분포 변화","method":"FIVE_WHY","analysis_data":{"why1":"분할 오차 증가","why2":"입력 대비 저하","why3":"촬영 프로토콜 변화"},"evidence_summary":"가상 검증 데이터 재평가 결과","completed_at":timezone.now()})
        capa,_=CAPA.objects.get_or_create(case=case,action_type="CORRECTIVE",defaults={"assignee":users["ANALYST"],"due_date":timezone.localdate()+timedelta(days=14),"action_detail":"프로토콜별 정규화 및 재검증 데이터셋 적용","status":"REVIEW_REQUESTED","created_by":users["RA_QA"]})
        # 동일 LOT 반복사례 3건과 시그널·후속 CAPA·리콜 검토를 포함한 완전 비식별 데모 흐름
        cases=[case]
        for index in (2,3):
            demo,_=IncidentCase.objects.get_or_create(case_number=f"PMS-DEMO-2026-00{index}",defaults={"occurred_at":timezone.now()-timedelta(days=10-index),"received_at":timezone.now()-timedelta(days=9-index),"device":d,"lot":lot,"event_type":"FLOW_INTERRUPTION","description":f"동일 LOT 반복 이상사례 {index}","patient_pseudonym":f"DEMO-PSEUDO-00{index}","created_by":users["STAFF"]})
            cases.append(demo)
        case.event_type="FLOW_INTERRUPTION";case.save(update_fields=["event_type"])
        SignalDetectionRule.objects.get_or_create(name="동일 기기·LOT·유형 30일 3건",defaults={"window_days":30,"threshold":3,"created_by":users["ADMIN"]})
        signals=detect_safety_signals(users["ADMIN"])
        follow_up,_=CAPA.objects.get_or_create(case=case,action_type="PREVENTIVE",defaults={"assignee":users["ANALYST"],"due_date":timezone.localdate()+timedelta(days=30),"action_detail":"효과성 실패에 따른 추가 재발방지 CAPA","created_by":users["RA_QA"]})
        CAPAEffectivenessEvaluation.objects.get_or_create(capa=capa,defaults={"scheduled_date":timezone.localdate(),"evaluator":users["RA_QA"],"method":"동일 LOT 재발률 확인","result":"INEFFECTIVE","evidence":"가상 재발 사례 확인","evaluated_at":timezone.now(),"follow_up_capa":follow_up})
        if signals:
            recall,_=Recall.objects.get_or_create(title="DEMO-LOT-2601 리콜 검토",defaults={"reason":"동일 LOT 반복 이상사례 시그널","risk_class":"II","status":"REVIEW","start_date":timezone.localdate(),"created_by":users["RA_QA"],"source_case":case,"source_signal":signals[0]})
            RecallScope.objects.get_or_create(recall=recall,defaults={"udi":udi,"lot":lot})
        self.stdout.write(self.style.SUCCESS("UDI·PMS 데모 데이터 생성 완료"))
