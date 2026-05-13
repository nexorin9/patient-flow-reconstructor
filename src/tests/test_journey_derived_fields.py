"""等待时长计算和时间异常标记 - 单元测试"""

import pytest
from datetime import datetime, timedelta
from src.models import JourneyNode, PatientJourney, ScanEvent
from src.patient_journey_builder import PatientJourneyBuilder


class TestWaitTimeCalculation:
    """测试等待时长计算"""

    def test_calculate_inter_arrival_normal(self):
        """正常场景：节点间等待时长计算"""
        builder = PatientJourneyBuilder()

        # 创建动线：3个节点，时间间隔分别为 10 分钟和 20 分钟
        journey = PatientJourney(patient_id="P001")
        t0 = datetime(2024, 1, 1, 8, 0, 0)
        t1 = datetime(2024, 1, 1, 8, 10, 0)
        t2 = datetime(2024, 1, 1, 8, 30, 0)

        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t0, location="入口", event_type="access"
        )))
        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t1, location="签到", event_type="checkin"
        )))
        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t2, location="检查室", event_type="scan"
        )))

        builder.calculate_inter_arrival(journey)

        # 第1个节点的等待时长应为 None（没有前一个节点）
        assert journey.nodes[0].wait_minutes is None
        # 第2个节点等待时长应为 10 分钟
        assert journey.nodes[1].wait_minutes == 10.0
        # 第3个节点等待时长应为 20 分钟
        assert journey.nodes[2].wait_minutes == 20.0

    def test_calculate_inter_arrival_single_node(self):
        """边界场景：只有一个节点"""
        builder = PatientJourneyBuilder()
        journey = PatientJourney(patient_id="P001")
        t0 = datetime(2024, 1, 1, 8, 0, 0)
        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t0, location="入口", event_type="access"
        )))

        builder.calculate_inter_arrival(journey)
        assert journey.nodes[0].wait_minutes is None

    def test_calculate_inter_arrival_empty_journey(self):
        """边界场景：空动线"""
        builder = PatientJourneyBuilder()
        journey = PatientJourney(patient_id="P001")
        builder.calculate_inter_arrival(journey)  # 不应抛出异常


class TestTimeAnomalyDetection:
    """测试时间倒流异常检测"""

    def test_flag_time_anomaly_normal(self):
        """正常场景：时间顺序正确"""
        builder = PatientJourneyBuilder()

        journey = PatientJourney(patient_id="P001")
        t0 = datetime(2024, 1, 1, 8, 0, 0)
        t1 = datetime(2024, 1, 1, 8, 10, 0)
        t2 = datetime(2024, 1, 1, 8, 30, 0)

        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t0, location="入口", event_type="access"
        )))
        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t1, location="签到", event_type="checkin"
        )))
        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t2, location="检查室", event_type="scan"
        )))

        builder.flag_time_anomaly(journey)

        assert journey.nodes[0].is_time_anomaly is False
        assert journey.nodes[1].is_time_anomaly is False
        assert journey.nodes[2].is_time_anomaly is False

    def test_flag_time_anomaly_reversed(self):
        """异常场景：时间倒流"""
        builder = PatientJourneyBuilder()

        journey = PatientJourney(patient_id="P001")
        t0 = datetime(2024, 1, 1, 8, 30, 0)
        t1 = datetime(2024, 1, 1, 8, 10, 0)  # 时间倒流
        t2 = datetime(2024, 1, 1, 8, 0, 0)   # 时间继续倒流

        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t0, location="入口", event_type="access"
        )))
        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t1, location="签到", event_type="checkin"
        )))
        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t2, location="检查室", event_type="scan"
        )))

        builder.flag_time_anomaly(journey)

        assert journey.nodes[0].is_time_anomaly is False  # 第一个节点无法判断
        assert journey.nodes[1].is_time_anomaly is True   # t1 < t0，倒流
        assert journey.nodes[2].is_time_anomaly is True   # t2 < t1，倒流


class TestRepeatedLocationDetection:
    """测试重复地点异常检测"""

    def test_flag_repeated_location_normal(self):
        """正常场景：无重复地点或间隔超过阈值"""
        builder = PatientJourneyBuilder()

        journey = PatientJourney(patient_id="P001")
        t0 = datetime(2024, 1, 1, 8, 0, 0)
        t1 = datetime(2024, 1, 1, 8, 10, 0)  # 10分钟后回到同一地点
        t2 = datetime(2024, 1, 1, 8, 30, 0)  # 20分钟后再次回到同一地点

        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t0, location="入口", event_type="access"
        )))
        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t1, location="签到", event_type="checkin"
        )))
        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t2, location="签到", event_type="checkin"
        )))

        builder.flag_repeated_location(journey)

        # t1 与 t0 间隔10分钟 > 5分钟阈值，无异常
        assert journey.nodes[1].is_repeated_location is False
        # t2 与 t1 间隔20分钟 > 5分钟阈值，无异常
        assert journey.nodes[2].is_repeated_location is False

    def test_flag_repeated_location_anomaly(self):
        """异常场景：同一地点短时间内重复出现"""
        builder = PatientJourneyBuilder()

        journey = PatientJourney(patient_id="P001")
        t0 = datetime(2024, 1, 1, 8, 0, 0)
        t1 = datetime(2024, 1, 1, 8, 3, 0)  # 3分钟后回到同一地点（异常）
        t2 = datetime(2024, 1, 1, 8, 10, 0)  # 10分钟后再次回到同一地点（正常）

        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t0, location="签到", event_type="checkin"
        )))
        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t1, location="签到", event_type="checkin"
        )))
        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t2, location="签到", event_type="checkin"
        )))

        builder.flag_repeated_location(journey)

        # t1 与 t0 间隔3分钟 < 5分钟阈值，异常
        assert journey.nodes[1].is_repeated_location is True
        # t2 与 t1 间隔7分钟 > 5分钟阈值，无异常
        assert journey.nodes[2].is_repeated_location is False

    def test_flag_repeated_location_different_threshold(self):
        """自定义阈值场景"""
        builder = PatientJourneyBuilder()

        journey = PatientJourney(patient_id="P001")
        t0 = datetime(2024, 1, 1, 8, 0, 0)
        t1 = datetime(2024, 1, 1, 8, 12, 0)  # 12分钟

        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t0, location="签到", event_type="checkin"
        )))
        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t1, location="签到", event_type="checkin"
        )))

        # 使用 10 分钟阈值，12分钟间隔 > 10分钟，无异常
        builder.flag_repeated_location(journey, threshold_minutes=10.0)
        assert journey.nodes[1].is_repeated_location is False

    def test_flag_repeated_location_normalized(self):
        """使用标准化地点名称"""
        builder = PatientJourneyBuilder()

        journey = PatientJourney(patient_id="P001")
        t0 = datetime(2024, 1, 1, 8, 0, 0)
        t1 = datetime(2024, 1, 1, 8, 3, 0)

        n0 = JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t0, location="1号楼3层CT1", event_type="scan"
        ))
        n0.normalized_location = "CT室1"

        n1 = JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t1, location="CT室1", event_type="scan"
        ))
        n1.normalized_location = "CT室1"

        journey.add_node(n0)
        journey.add_node(n1)

        builder.flag_repeated_location(journey)

        # 标准化后为同一地点，3分钟间隔 < 5分钟阈值，异常
        assert journey.nodes[1].is_repeated_location is True


class TestAddDerivedFields:
    """测试 add_derived_fields 整体功能"""

    def test_add_derived_fields_complete(self):
        """完整流程测试：等待时长 + 两种异常标记"""
        builder = PatientJourneyBuilder()

        journey = PatientJourney(patient_id="P001")
        t0 = datetime(2024, 1, 1, 8, 0, 0)
        t1 = datetime(2024, 1, 1, 8, 10, 0)
        t2 = datetime(2024, 1, 1, 8, 12, 0)  # 2分钟后回到同一地点（重复异常）

        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t0, location="入口", event_type="access"
        )))
        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t1, location="签到", event_type="checkin"
        )))
        journey.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=t2, location="签到", event_type="checkin"
        )))

        journeys = builder.add_derived_fields([journey])

        assert len(journeys) == 1
        j = journeys[0]

        # 检查等待时长
        assert j.nodes[0].wait_minutes is None
        assert j.nodes[1].wait_minutes == 10.0
        assert j.nodes[2].wait_minutes == 2.0

        # 检查时间异常（无）
        assert j.nodes[0].is_time_anomaly is False
        assert j.nodes[1].is_time_anomaly is False
        assert j.nodes[2].is_time_anomaly is False

        # 检查重复地点异常（有）
        assert j.nodes[0].is_repeated_location is False
        assert j.nodes[1].is_repeated_location is False
        assert j.nodes[2].is_repeated_location is True

    def test_add_derived_fields_empty_list(self):
        """边界场景：空列表"""
        builder = PatientJourneyBuilder()
        result = builder.add_derived_fields([])
        assert result == []

    def test_add_derived_fields_multiple_journeys(self):
        """多个患者动线"""
        builder = PatientJourneyBuilder()

        # 患者1
        j1 = PatientJourney(patient_id="P001")
        j1.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=datetime(2024, 1, 1, 8, 0), location="A", event_type="access"
        )))
        j1.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P001", timestamp=datetime(2024, 1, 1, 8, 5), location="B", event_type="checkin"
        )))

        # 患者2
        j2 = PatientJourney(patient_id="P002")
        j2.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P002", timestamp=datetime(2024, 1, 1, 9, 0), location="A", event_type="access"
        )))
        j2.add_node(JourneyNode(scan_event=ScanEvent(
            patient_id="P002", timestamp=datetime(2024, 1, 1, 9, 20), location="B", event_type="checkin"
        )))

        journeys = builder.add_derived_fields([j1, j2])

        assert len(journeys) == 2
        assert j1.nodes[1].wait_minutes == 5.0
        assert j2.nodes[1].wait_minutes == 20.0