"""单元测试：BottleneckDetector 堵点检测引擎"""

import pytest
from datetime import datetime, timedelta
from src.models import PatientJourney, JourneyNode, ScanEvent
from src.bottleneck_detector import BottleneckDetector
import pandas as pd


def make_journey(patient_id, wait_minutes_list, anomaly_flags=None):
    """构建测试用 PatientJourney"""
    journey = PatientJourney(patient_id=patient_id)
    base_time = datetime(2026, 5, 10, 8, 0, 0)
    anomaly_flags = anomaly_flags or [False] * len(wait_minutes_list)

    prev_time = base_time
    for i, (wait, is_anomaly) in enumerate(zip(wait_minutes_list, anomaly_flags)):
        node = JourneyNode(
            scan_event=ScanEvent(
                patient_id=patient_id,
                timestamp=prev_time + timedelta(minutes=wait),
                location=f"Location_{i % 3}",
                event_type="access",
            ),
            wait_minutes=wait,
            is_wait_anomaly=is_anomaly,
            normalized_location=f"Location_{i % 3}",
        )
        journey.add_node(node)
        prev_time = node.scan_event.timestamp
    return journey


def make_stats_df():
    """构建测试用地点统计 DataFrame"""
    return pd.DataFrame([
        {"location": "Location_0", "mean_wait": 45.0, "std_wait": 10.0, "min_wait": 30.0,
         "q25_wait": 35.0, "median_wait": 42.0, "q75_wait": 55.0, "max_wait": 70.0,
         "patient_count": 20, "anomaly_ratio": 0.15},
        {"location": "Location_1", "mean_wait": 20.0, "std_wait": 5.0, "min_wait": 10.0,
         "q25_wait": 15.0, "median_wait": 18.0, "q75_wait": 25.0, "max_wait": 35.0,
         "patient_count": 25, "anomaly_ratio": 0.05},
        {"location": "Location_2", "mean_wait": 60.0, "std_wait": 15.0, "min_wait": 40.0,
         "q25_wait": 50.0, "median_wait": 58.0, "q75_wait": 70.0, "max_wait": 90.0,
         "patient_count": 15, "anomaly_ratio": 0.30},
    ])


class TestRankLocations:
    def test_rank_by_mean_wait_descending(self):
        """测试按平均等待时长降序排列"""
        detector = BottleneckDetector()
        df = make_stats_df()
        ranked = detector.rank_locations(df)
        assert ranked["mean_wait"].tolist() == [60.0, 45.0, 20.0]
        assert ranked["location"].iloc[0] == "Location_2"
        assert ranked["location"].iloc[1] == "Location_0"
        assert ranked["location"].iloc[2] == "Location_1"

    def test_empty_df(self):
        """空 DataFrame 返回空"""
        detector = BottleneckDetector()
        ranked = detector.rank_locations(pd.DataFrame())
        assert ranked.empty


class TestAddWaitPercentile:
    def test_percentile_added(self):
        """测试百分位列已添加"""
        detector = BottleneckDetector()
        df = make_stats_df()
        result = detector.add_wait_percentile(df)
        assert "percentile" in result.columns
        # Location_2 (60min) 最高，应接近 100
        # Location_0 (45min) 中间
        # Location_1 (20min) 最低，应接近 0
        assert result["percentile"].min() < result["percentile"].max()

    def test_empty_df_unchanged(self):
        """空 DataFrame 返回空"""
        detector = BottleneckDetector()
        result = detector.add_wait_percentile(pd.DataFrame())
        assert result.empty


class TestDetectSystemicBottleneck:
    def test_detect_top_10_percent(self):
        """测试检测第 90 百分位以上的系统性堵点"""
        detector = BottleneckDetector()
        df = make_stats_df()
        # 90 百分位阈值 = 第三个值（60 是最大值，45 是中位，20 是最小）
        # quantile(0.9) 会是 54 左右（插值），所以 Location_2 (60) 会被选中
        systemic = detector.detect_systemic_bottleneck(df, percentile=90)
        assert len(systemic) >= 1
        assert "Location_2" in systemic["location"].values

    def test_empty_df_returns_empty(self):
        """空 DataFrame 返回空"""
        detector = BottleneckDetector()
        result = detector.detect_systemic_bottleneck(pd.DataFrame())
        assert result.empty


class TestCalculatePatientImpact:
    def test_affected_patients_count(self):
        """测试受影响患者计数"""
        detector = BottleneckDetector()
        journeys = [
            make_journey("P1", [10, 20, 30], [False, True, False]),
            make_journey("P2", [10, 20, 30], [False, False, False]),
            make_journey("P3", [10, 20, 30], [False, True, True]),
        ]
        # Location_1 (normalized) 对应 index 1 和 2 的节点，都有 wait_minutes=20 且 is_wait_anomaly=True
        # P1 在 index 1 有异常，P3 在 index 1 和 2 有异常
        impact = detector.calculate_patient_impact(journeys, "Location_1")
        assert impact == 2  # P1 and P3


class TestGenerateBottleneckList:
    def test_top_n_bottlenecks(self):
        """测试生成 TOP N 堵点清单"""
        detector = BottleneckDetector()
        stats_df = make_stats_df()
        journeys = [
            make_journey("P1", [10, 20, 30], [False, True, False]),
            make_journey("P2", [10, 20, 30], [False, False, False]),
        ]
        bottlenecks = detector.generate_bottleneck_list(stats_df, journeys, top_n=2)
        assert len(bottlenecks) == 2
        assert bottlenecks[0]["location"] == "Location_2"
        assert bottlenecks[1]["location"] == "Location_0"
        # 检查必要字段
        for b in bottlenecks:
            assert "mean_wait" in b
            assert "median_wait" in b
            assert "affected_patients" in b
            assert "anomaly_ratio" in b


class TestGenerateBottleneckReport:
    def test_report_structure(self):
        """测试报告结构完整性"""
        detector = BottleneckDetector()
        bottlenecks = [
            {"location": "CT室", "mean_wait": 45.0, "median_wait": 40.0, "max_wait": 70.0,
             "std_wait": 15.0, "patient_count": 20, "anomaly_ratio": 0.15, "affected_patients": 5},
        ]
        wait_summary = {"total_patients": 100, "total_locations": 10, "overall_mean_wait": 25.0,
                        "overall_median_wait": 22.0}
        report = detector.generate_bottleneck_report(bottlenecks, wait_summary)
        assert "summary" in report
        assert "bottlenecks" in report
        assert report["summary"]["total_bottlenecks"] == 1
        assert report["summary"]["total_patients_analyzed"] == 100


class TestReportToHtmlSnippet:
    def test_html_snippet_generated(self):
        """测试 HTML 片段生成"""
        detector = BottleneckDetector()
        report = {
            "summary": {"total_bottlenecks": 1, "total_patients_analyzed": 100,
                        "total_locations_analyzed": 10, "overall_mean_wait": 25.0,
                        "overall_median_wait": 22.0},
            "bottlenecks": [
                {"location": "CT室", "mean_wait": 45.0, "median_wait": 40.0,
                 "max_wait": 70.0, "anomaly_ratio": 0.15, "affected_patients": 5},
            ],
        }
        html = detector.report_to_html_snippet(report)
        assert "CT室" in html
        assert "45.0" in html
        assert "<table" in html
        assert "堵点分析报告" in html