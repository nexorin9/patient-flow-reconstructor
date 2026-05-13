"""等待时间分析引擎：按地点计算等待时长统计、分布特征、异常检测"""

from typing import Dict, List, Optional, Tuple

import pandas as pd

from src.models import JourneyNode, PatientJourney


class WaitTimeAnalyzer:
    """等待时间分析器"""

    def calculate_wait_by_location(self, journeys: List[PatientJourney]) -> Dict[str, List[float]]:
        """
        按物理地点分组收集等待时长

        Args:
            journeys: PatientJourney 列表（需已调用 add_derived_fields）

        Returns:
            Dict[地点名称, [等待时长列表]]
        """
        location_waits: Dict[str, List[float]] = {}

        for journey in journeys:
            for node in journey.nodes:
                if node.wait_minutes is None:
                    continue
                # 等待时长归属于目的地点（即当前节点的地点）
                location = node.normalized_location or node.scan_event.location
                if location not in location_waits:
                    location_waits[location] = []
                location_waits[location].append(node.wait_minutes)

        return location_waits

    def calculate_distribution_stats(self, wait_series: List[float]) -> Dict[str, Optional[float]]:
        """
        计算等待时长的分布统计量

        Args:
            wait_series: 等待时长列表

        Returns:
            Dict[stat_name, value]，包含 mean, std, min, q25, median, q75, max
        """
        if not wait_series:
            return {
                "mean": None,
                "std": None,
                "min": None,
                "q25": None,
                "median": None,
                "q75": None,
                "max": None,
                "count": 0,
            }

        series = pd.Series(wait_series)
        return {
            "mean": float(series.mean()),
            "std": float(series.std()) if len(series) > 1 else 0.0,
            "min": float(series.min()),
            "q25": float(series.quantile(0.25)),
            "median": float(series.quantile(0.50)),
            "q75": float(series.quantile(0.75)),
            "max": float(series.max()),
            "count": len(series),
        }

    def generate_location_stats_df(self, journeys: List[PatientJourney]) -> pd.DataFrame:
        """
        生成地点等待时间统计 DataFrame

        Args:
            journeys: PatientJourney 列表

        Returns:
            DataFrame，列为 location, mean_wait, std_wait, min_wait, q25_wait, median_wait, q75_wait, max_wait, patient_count, anomaly_ratio
        """
        location_waits = self.calculate_wait_by_location(journeys)

        rows = []
        for location, waits in location_waits.items():
            stats = self.calculate_distribution_stats(waits)

            # 计算异常比例（等待时间超过 60 分钟视为异常，这里可配置）
            anomaly_count = sum(1 for w in waits if w > 60)
            anomaly_ratio = anomaly_count / len(waits) if waits else 0.0

            rows.append({
                "location": location,
                "mean_wait": stats["mean"],
                "std_wait": stats["std"],
                "min_wait": stats["min"],
                "q25_wait": stats["q25"],
                "median_wait": stats["median"],
                "q75_wait": stats["q75"],
                "max_wait": stats["max"],
                "patient_count": stats["count"],
                "anomaly_ratio": anomaly_ratio,
            })

        df = pd.DataFrame(rows)
        if not df.empty:
            df = df.sort_values("mean_wait", ascending=False)
        return df

    def calculate_control_limits(
        self, wait_series: List[float], sigma_n: float = 2.0
    ) -> Tuple[float, float, float]:
        """
        计算 SPC 控制限

        Args:
            wait_series: 等待时长列表
            sigma_n: 控制限倍数（默认 ±2σ）

        Returns:
            (ucl, center_line, lcl)，上控制限、中心线、下控制限
        """
        if len(wait_series) < 3:
            # 数据不足时，返回宽松限制
            return 60.0, 30.0, 0.0

        series = pd.Series(wait_series)
        mean = series.mean()
        std = series.std()
        ucl = mean + sigma_n * std
        lcl = max(0.0, mean - sigma_n * std)  # 等待时间不能为负
        return float(ucl), float(mean), float(lcl)

    def detect_spc_violations(
        self, wait_series: List[float], sigma_n: float = 2.0
    ) -> List[int]:
        """
        检测超过 SPC 控制限的节点索引

        Args:
            wait_series: 等待时长列表
            sigma_n: 控制限倍数

        Returns:
            超过控制限的节点索引列表
        """
        if len(wait_series) < 3:
            return []

        ucl, _, lcl = self.calculate_control_limits(wait_series, sigma_n)
        violations = []
        for i, w in enumerate(wait_series):
            if w > ucl or w < lcl:
                violations.append(i)
        return violations

    def detect_trend_violations(
        self, wait_series: List[float], run_length: int = 7
    ) -> List[int]:
        """
        检测连续上升/下降趋势（Western Electric Rules 子集）

        Args:
            wait_series: 等待时长列表
            run_length: 连续点数（默认7）

        Returns:
            趋势最后一个节点索引列表
        """
        if len(wait_series) < run_length:
            return []

        violations = []
        # 检测连续上升
        for i in range(run_length - 1, len(wait_series)):
            segment = wait_series[i - run_length + 1 : i + 1]
            if all(segment[j] < segment[j + 1] for j in range(run_length - 1)):
                violations.append(i)
        # 检测连续下降
        for i in range(run_length - 1, len(wait_series)):
            segment = wait_series[i - run_length + 1 : i + 1]
            if all(segment[j] > segment[j + 1] for j in range(run_length - 1)):
                violations.append(i)
        return violations

    def flag_anomaly_nodes(self, journeys: List[PatientJourney]) -> List[PatientJourney]:
        """
        在动线中标记等待时间异常节点（SPC）

        Args:
            journeys: PatientJourney 列表

        Returns:
            修改后的 journeys
        """
        # 按地点分组收集等待时长
        location_waits = self.calculate_wait_by_location(journeys)

        # 计算每个地点的控制限
        location_limits: Dict[str, Tuple[float, float, float]] = {}
        for location, waits in location_waits.items():
            location_limits[location] = self.calculate_control_limits(waits)

        # 标记异常节点
        for journey in journeys:
            for i, node in enumerate(journey.nodes):
                if node.wait_minutes is None:
                    continue
                location = node.normalized_location or node.scan_event.location
                if location in location_limits:
                    ucl, _, lcl = location_limits[location]
                    if node.wait_minutes > ucl or node.wait_minutes < lcl:
                        journey.nodes[i].is_wait_anomaly = True

        return journeys

    def generate_wait_summary(self, journeys: List[PatientJourney]) -> Dict:
        """
        生成等待时间汇总统计

        Args:
            journeys: PatientJourney 列表

        Returns:
            汇总 Dict
        """
        location_waits = self.calculate_wait_by_location(journeys)

        all_waits = []
        for waits in location_waits.values():
            all_waits.extend(waits)

        total_patients = len(set(j.patient_id for j in journeys))
        total_locations = len(location_waits)
        overall_stats = self.calculate_distribution_stats(all_waits)

        # 异常节点统计
        anomaly_count = sum(
            1 for j in journeys for n in j.nodes if n.is_wait_anomaly
        )
        total_nodes = sum(len(j.nodes) for j in journeys)

        return {
            "total_patients": total_patients,
            "total_locations": total_locations,
            "total_scan_events": total_nodes,
            "overall_mean_wait": overall_stats["mean"],
            "overall_median_wait": overall_stats["median"],
            "overall_std_wait": overall_stats["std"],
            "anomaly_count": anomaly_count,
            "anomaly_ratio": anomaly_count / total_nodes if total_nodes > 0 else 0.0,
        }

    def to_json(self, summary: Dict) -> str:
        """序列化为 JSON 字符串"""
        import json

        return json.dumps(summary, ensure_ascii=False, indent=2)

    def to_csv(self, summary: Dict) -> str:
        """导出为 CSV 格式（来自 generate_wait_summary）"""
        # 扁平化 summary 并转为 CSV
        import json

        flat = {
            "总患者数": summary.get("total_patients", 0),
            "总地点数": summary.get("total_locations", 0),
            "总刷卡事件": summary.get("total_scan_events", 0),
            "平均等待时长(分钟)": summary.get("overall_mean_wait", 0),
            "中位等待时长(分钟)": summary.get("overall_median_wait", 0),
            "等待时长标准差": summary.get("overall_std_wait", 0),
            "异常节点数": summary.get("anomaly_count", 0),
            "异常比例": f"{summary.get('anomaly_ratio', 0) * 100:.1f}%",
        }
        return "指标,值\n" + "\n".join(f'"{k}",{v}' for k, v in flat.items())
