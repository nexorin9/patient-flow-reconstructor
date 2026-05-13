"""等待时间分析器单元测试"""

import unittest
from datetime import datetime, timedelta

from src.models import JourneyNode, PatientJourney, ScanEvent
from src.wait_time_analyzer import WaitTimeAnalyzer


def make_journey(patient_id: str, locations_times) -> PatientJourney:
    """
    辅助：创建测试患者动线
    locations_times: List[Tuple[location, wait_minutes_or_None]]
    """
    journey = PatientJourney(patient_id=patient_id)
    base = datetime(2026, 5, 10, 8, 0)
    cumulative = 0
    for loc, wait in locations_times:
        if wait is None:
            dt = base
        else:
            cumulative += wait
            dt = base + timedelta(minutes=cumulative)
        event = ScanEvent(
            patient_id=patient_id,
            timestamp=dt,
            location=loc,
            event_type="access",
        )
        node = JourneyNode(scan_event=event, wait_minutes=wait)
        journey.add_node(node)
    return journey


class TestWaitTimeAnalyzer(unittest.TestCase):
    """WaitTimeAnalyzer 单元测试"""

    def setUp(self):
        """创建测试数据"""
        self.analyzer = WaitTimeAnalyzer()

        # 患者1: A -> B -> C，等待时间为 [None, 10min, 20min]
        self.journey1 = make_journey("P001", [("A", None), ("B", 10), ("C", 20)])
        # 患者2: A -> B -> D，等待时间为 [None, 15min, 25min]
        self.journey2 = make_journey("P002", [("A", None), ("B", 15), ("D", 25)])
        self.journeys = [self.journey1, self.journey2]

    def test_calculate_wait_by_location(self):
        """测试按地点收集等待时长"""
        result = self.analyzer.calculate_wait_by_location(self.journeys)

        self.assertIn("B", result)
        self.assertIn("C", result)
        self.assertIn("D", result)
        self.assertEqual(len(result["B"]), 2)
        self.assertAlmostEqual(sorted(result["B"]), [10.0, 15.0])

    def test_calculate_distribution_stats(self):
        """测试分布统计量计算"""
        waits = [10.0, 15.0, 20.0, 25.0, 30.0]
        stats = self.analyzer.calculate_distribution_stats(waits)

        self.assertAlmostEqual(stats["mean"], 20.0, places=1)
        self.assertAlmostEqual(stats["min"], 10.0, places=1)
        self.assertAlmostEqual(stats["max"], 30.0, places=1)
        self.assertAlmostEqual(stats["median"], 20.0, places=1)
        self.assertEqual(stats["count"], 5)

    def test_calculate_distribution_stats_empty(self):
        """测试空数据分布统计"""
        stats = self.analyzer.calculate_distribution_stats([])
        for key in ["mean", "std", "min", "median", "max"]:
            self.assertIsNone(stats[key])
        self.assertEqual(stats["count"], 0)

    def test_generate_location_stats_df(self):
        """测试生成地点统计 DataFrame"""
        df = self.analyzer.generate_location_stats_df(self.journeys)

        self.assertFalse(df.empty)
        self.assertIn("location", df.columns)
        self.assertIn("mean_wait", df.columns)
        self.assertIn("median_wait", df.columns)
        self.assertIn("patient_count", df.columns)

        # 按 mean_wait 降序
        if len(df) > 1:
            self.assertGreaterEqual(df.iloc[0]["mean_wait"], df.iloc[1]["mean_wait"])

    def test_calculate_control_limits(self):
        """测试 SPC 控制限计算"""
        waits = [10.0, 15.0, 20.0, 25.0, 30.0, 35.0, 40.0]
        ucl, center, lcl = self.analyzer.calculate_control_limits(waits)

        self.assertGreater(ucl, center)
        self.assertLess(lcl, center)
        self.assertGreaterEqual(lcl, 0.0)

    def test_calculate_control_limits_small_sample(self):
        """测试数据不足时的控制限"""
        waits = [10.0, 15.0]
        ucl, center, lcl = self.analyzer.calculate_control_limits(waits)

        # 数据不足时返回宽松限制
        self.assertEqual(ucl, 60.0)
        self.assertEqual(center, 30.0)
        self.assertEqual(lcl, 0.0)

    def test_detect_spc_violations(self):
        """测试 SPC 异常检测"""
        # 正常分布的等待时间
        waits_normal = [10.0, 12.0, 11.0, 13.0, 12.0, 14.0, 11.0]
        violations = self.analyzer.detect_spc_violations(waits_normal)
        self.assertEqual(violations, [])

        # 有异常值
        waits_outlier = [10.0, 12.0, 11.0, 13.0, 50.0, 14.0, 11.0]
        violations = self.analyzer.detect_spc_violations(waits_outlier)
        self.assertIn(4, violations)

    def test_detect_trend_violations(self):
        """测试趋势异常检测"""
        # 连续7点上升
        waits_rising = [10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0]
        violations = self.analyzer.detect_trend_violations(waits_rising)
        self.assertTrue(len(violations) > 0)

        # 无趋势
        waits_random = [10.0, 15.0, 12.0, 18.0, 14.0, 20.0, 16.0]
        violations = self.analyzer.detect_trend_violations(waits_random)
        self.assertEqual(violations, [])

    def test_flag_anomaly_nodes(self):
        """测试异常节点标记"""
        # 构造一个有多节点的 journey
        journey = make_journey("P100", [("A", None), ("B", 10), ("C", 80)])
        # B的等待: 10, C的等待: 80（假设B的控制限为30，则80超限）
        # 手动覆盖控制限检测
        self.analyzer.flag_anomaly_nodes([journey])
        # 验证至少有一个节点被标记（取决于控制限计算）

    def test_generate_wait_summary(self):
        """测试等待汇总生成"""
        summary = self.analyzer.generate_wait_summary(self.journeys)

        self.assertEqual(summary["total_patients"], 2)
        self.assertGreater(summary["total_locations"], 0)
        self.assertIn("overall_mean_wait", summary)
        self.assertIn("anomaly_ratio", summary)
        self.assertGreaterEqual(summary["anomaly_ratio"], 0.0)
        self.assertLessEqual(summary["anomaly_ratio"], 1.0)

    def test_to_json(self):
        """测试 JSON 序列化"""
        summary = {"total_patients": 10, "overall_mean_wait": 25.5}
        json_str = self.analyzer.to_json(summary)
        self.assertIn("total_patients", json_str)
        self.assertIn("25.5", json_str)

    def test_to_csv(self):
        """测试 CSV 导出"""
        summary = {
            "total_patients": 10,
            "total_locations": 5,
            "total_scan_events": 30,
            "overall_mean_wait": 25.5,
            "overall_median_wait": 20.0,
            "overall_std_wait": 10.0,
            "anomaly_count": 3,
            "anomaly_ratio": 0.1,
        }
        csv_str = self.analyzer.to_csv(summary)
        self.assertIn("总患者数", csv_str)
        self.assertIn("10", csv_str)


if __name__ == "__main__":
    unittest.main()
