"""PatientJourneyBuilder 单元测试"""

from datetime import datetime, timedelta

import pandas as pd
import pytest

from src.models import ScanEvent
from src.patient_journey_builder import PatientJourneyBuilder


class TestPatientJourneyBuilder:
    """PatientJourneyBuilder 测试"""

    def test_build_journey_basic(self):
        """测试基本动线构建"""
        builder = PatientJourneyBuilder()

        # 创建测试数据
        df = pd.DataFrame([
            {
                "patient_id": "P001",
                "timestamp": datetime(2024, 1, 1, 9, 0),
                "location": "门诊入口",
                "event_type": "access",
            },
            {
                "patient_id": "P001",
                "timestamp": datetime(2024, 1, 1, 9, 15),
                "location": "内科签到",
                "event_type": "checkin",
            },
            {
                "patient_id": "P001",
                "timestamp": datetime(2024, 1, 1, 9, 30),
                "location": "CT室",
                "event_type": "scan",
            },
        ])

        journeys = builder.build_journey(df)

        assert len(journeys) == 1
        assert journeys[0].patient_id == "P001"
        assert len(journeys[0].nodes) == 3
        # 验证按时序排列
        assert journeys[0].nodes[0].scan_event.location == "门诊入口"
        assert journeys[0].nodes[1].scan_event.location == "内科签到"
        assert journeys[0].nodes[2].scan_event.location == "CT室"

    def test_build_journey_multiple_patients(self):
        """测试多患者动线构建"""
        builder = PatientJourneyBuilder()

        df = pd.DataFrame([
            {
                "patient_id": "P001",
                "timestamp": datetime(2024, 1, 1, 9, 0),
                "location": "门诊入口",
                "event_type": "access",
            },
            {
                "patient_id": "P002",
                "timestamp": datetime(2024, 1, 1, 9, 0),
                "location": "门诊入口",
                "event_type": "access",
            },
            {
                "patient_id": "P001",
                "timestamp": datetime(2024, 1, 1, 9, 30),
                "location": "CT室",
                "event_type": "scan",
            },
        ])

        journeys = builder.build_journey(df)

        assert len(journeys) == 2
        patient_ids = {j.patient_id for j in journeys}
        assert patient_ids == {"P001", "P002"}

    def test_group_by_patient(self):
        """测试按患者分组"""
        builder = PatientJourneyBuilder()

        df = pd.DataFrame([
            {"patient_id": "P001", "timestamp": datetime(2024, 1, 1, 9, 0), "location": "A", "event_type": "access"},
            {"patient_id": "P001", "timestamp": datetime(2024, 1, 1, 9, 10), "location": "B", "event_type": "access"},
            {"patient_id": "P002", "timestamp": datetime(2024, 1, 1, 9, 0), "location": "C", "event_type": "access"},
        ])

        groups = builder.group_by_patient(df)

        assert len(groups) == 2
        assert len(groups["P001"]) == 2
        assert len(groups["P002"]) == 1

    def test_sort_scans_by_time(self):
        """测试按时序排序"""
        builder = PatientJourneyBuilder()

        # 创建乱序数据
        df = pd.DataFrame([
            {
                "patient_id": "P001",
                "timestamp": datetime(2024, 1, 1, 10, 0),
                "location": "later",
                "event_type": "access",
            },
            {
                "patient_id": "P001",
                "timestamp": datetime(2024, 1, 1, 9, 0),
                "location": "earlier",
                "event_type": "access",
            },
            {
                "patient_id": "P001",
                "timestamp": datetime(2024, 1, 1, 9, 30),
                "location": "middle",
                "event_type": "access",
            },
        ])

        sorted_events = builder.sort_scans_by_time(df)

        assert len(sorted_events) == 3
        assert sorted_events[0].location == "earlier"
        assert sorted_events[1].location == "middle"
        assert sorted_events[2].location == "later"

    def test_build_single_journey(self):
        """测试单个患者动线构建"""
        builder = PatientJourneyBuilder()

        scans = [
            ScanEvent(
                patient_id="P001",
                timestamp=datetime(2024, 1, 1, 9, 0),
                location="入口",
                event_type="access",
            ),
            ScanEvent(
                patient_id="P001",
                timestamp=datetime(2024, 1, 1, 9, 15),
                location="科室",
                event_type="checkin",
            ),
        ]

        journey = builder.build_single_journey("P001", scans)

        assert journey.patient_id == "P001"
        assert len(journey.nodes) == 2
        assert journey.nodes[0].scan_event.location == "入口"
        assert journey.nodes[1].scan_event.location == "科室"

    def test_build_journey_empty_dataframe(self):
        """测试空 DataFrame"""
        builder = PatientJourneyBuilder()
        df = pd.DataFrame()

        journeys = builder.build_journey(df)

        assert len(journeys) == 0

    def test_build_journey_missing_patient_id(self):
        """测试缺少 patient_id 列"""
        builder = PatientJourneyBuilder()
        df = pd.DataFrame([
            {"timestamp": datetime(2024, 1, 1, 9, 0), "location": "A", "event_type": "access"},
        ])

        with pytest.raises(ValueError, match="patient_id"):
            builder.build_journey(df)

    def test_get_journey(self):
        """测试获取指定患者动线"""
        builder = PatientJourneyBuilder()

        df = pd.DataFrame([
            {"patient_id": "P001", "timestamp": datetime(2024, 1, 1, 9, 0), "location": "A", "event_type": "access"},
        ])

        builder.build_journey(df)
        journey = builder.get_journey("P001")

        assert journey is not None
        assert journey.patient_id == "P001"

    def test_get_journey_not_found(self):
        """测试获取不存在的患者"""
        builder = PatientJourneyBuilder()
        journey = builder.get_journey("NONEXISTENT")
        assert journey is None

    def test_get_all_journeys(self):
        """测试获取所有动线"""
        builder = PatientJourneyBuilder()

        df = pd.DataFrame([
            {"patient_id": "P001", "timestamp": datetime(2024, 1, 1, 9, 0), "location": "A", "event_type": "access"},
            {"patient_id": "P002", "timestamp": datetime(2024, 1, 1, 9, 0), "location": "B", "event_type": "access"},
        ])

        builder.build_journey(df)
        all_journeys = builder.get_all_journeys()

        assert len(all_journeys) == 2

    def test_sort_scans_by_time_out_of_order(self):
        """测试时间乱序情况"""
        builder = PatientJourneyBuilder()

        df = pd.DataFrame([
            {"patient_id": "P001", "timestamp": datetime(2024, 1, 1, 12, 0), "location": "noon", "event_type": "access"},
            {"patient_id": "P001", "timestamp": datetime(2024, 1, 1, 8, 0), "location": "morning", "event_type": "access"},
            {"patient_id": "P001", "timestamp": datetime(2024, 1, 1, 10, 0), "location": "midday", "event_type": "access"},
        ])

        sorted_events = builder.sort_scans_by_time(df)

        assert len(sorted_events) == 3
        assert sorted_events[0].location == "morning"
        assert sorted_events[1].location == "midday"
        assert sorted_events[2].location == "noon"

    def test_campus_id_extraction(self):
        """测试 campus_id 提取"""
        builder = PatientJourneyBuilder()

        scans = [
            ScanEvent(
                patient_id="P001",
                timestamp=datetime(2024, 1, 1, 9, 0),
                location="入口",
                event_type="access",
                campus_id="南院区",
            ),
            ScanEvent(
                patient_id="P001",
                timestamp=datetime(2024, 1, 1, 9, 15),
                location="科室",
                event_type="checkin",
                campus_id="南院区",
            ),
        ]

        journey = builder.build_single_journey("P001", scans)
        assert journey.campus_id == "南院区"

    def test_campus_id_mixed(self):
        """测试 campus_id 混用情况"""
        builder = PatientJourneyBuilder()

        scans = [
            ScanEvent(
                patient_id="P001",
                timestamp=datetime(2024, 1, 1, 9, 0),
                location="入口",
                event_type="access",
                campus_id="南院区",
            ),
            ScanEvent(
                patient_id="P001",
                timestamp=datetime(2024, 1, 1, 9, 15),
                location="科室",
                event_type="checkin",
                campus_id="北院区",
            ),
        ]

        journey = builder.build_single_journey("P001", scans)
        assert journey.campus_id is None  # 不一致时为 None