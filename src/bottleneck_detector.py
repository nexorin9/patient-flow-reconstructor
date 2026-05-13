"""堵点检测引擎：按等待时长排名、识别系统性堵点、生成报告"""

from typing import Dict, List, Optional, Tuple

import pandas as pd

from src.models import PatientJourney


class BottleneckDetector:
    """堵点检测器"""

    def rank_locations(self, wait_stats_df: pd.DataFrame) -> pd.DataFrame:
        """
        按平均等待时长降序排列所有地点

        Args:
            wait_stats_df: generate_location_stats_df 生成的 DataFrame

        Returns:
            按 mean_wait 降序排列的 DataFrame
        """
        if wait_stats_df.empty:
            return wait_stats_df
        return wait_stats_df.sort_values("mean_wait", ascending=False).reset_index(drop=True)

    def add_wait_percentile(self, wait_stats_df: pd.DataFrame) -> pd.DataFrame:
        """
        计算各地点等待时长的百分位排名

        Args:
            wait_stats_df: 地点统计 DataFrame

        Returns:
            增加 percentile 列的 DataFrame
        """
        if wait_stats_df.empty:
            return wait_stats_df
        df = wait_stats_df.copy()
        # 计算每个地点的等待时长在全局中的百分位
        df["percentile"] = df["mean_wait"].rank(pct=True) * 100
        return df

    def detect_systemic_bottleneck(
        self, wait_stats_df: pd.DataFrame, percentile: float = 90
    ) -> pd.DataFrame:
        """
        识别超过第 N 百分位的系统性堵点

        Args:
            wait_stats_df: 地点统计 DataFrame
            percentile: 百分位阈值（默认 90，即 top 10%）

        Returns:
            系统性堵点 DataFrame
        """
        if wait_stats_df.empty:
            return pd.DataFrame()

        df = wait_stats_df.copy()
        threshold = df["mean_wait"].quantile(percentile / 100.0)
        return df[df["mean_wait"] >= threshold].reset_index(drop=True)

    def calculate_patient_impact(
        self, journeys: List[PatientJourney], location: str
    ) -> int:
        """
        估算受某地点异常等待影响的患者数

        Args:
            journeys: PatientJourney 列表
            location: 地点名称（标准化后）

        Returns:
            受影响的患者数
        """
        affected = set()
        for journey in journeys:
            for node in journey.nodes:
                node_loc = node.normalized_location or node.scan_event.location
                if node_loc == location and node.is_wait_anomaly:
                    affected.add(journey.patient_id)
        return len(affected)

    def generate_bottleneck_list(
        self, wait_stats_df: pd.DataFrame, journeys: List[PatientJourney], top_n: int = 10
    ) -> List[Dict]:
        """
        生成 TOP N 堵点清单

        Args:
            wait_stats_df: 地点统计 DataFrame
            journeys: PatientJourney 列表（用于计算患者影响量）
            top_n: 返回前 N 个（默认 10）

        Returns:
            堵点列表，每项含 location, mean_wait, anomaly_ratio, patient_count, affected_patients
        """
        if wait_stats_df.empty:
            return []

        ranked = self.rank_locations(wait_stats_df)
        bottlenecks = []
        for _, row in ranked.head(top_n).iterrows():
            location = row["location"]
            affected = self.calculate_patient_impact(journeys, location)
            bottlenecks.append(
                {
                    "location": location,
                    "mean_wait": row["mean_wait"],
                    "median_wait": row["median_wait"],
                    "max_wait": row["max_wait"],
                    "std_wait": row["std_wait"],
                    "patient_count": int(row["patient_count"]),
                    "anomaly_ratio": row["anomaly_ratio"],
                    "affected_patients": affected,
                }
            )
        return bottlenecks

    def generate_bottleneck_report(
        self,
        bottlenecks: List[Dict],
        wait_summary: Dict,
    ) -> Dict:
        """
        生成完整堵点报告 JSON

        Args:
            bottlenecks: generate_bottleneck_list 返回的堵点列表
            wait_summary: WaitTimeAnalyzer.generate_wait_summary 返回的汇总

        Returns:
            完整堵点报告 Dict
        """
        return {
            "summary": {
                "total_bottlenecks": len(bottlenecks),
                "total_patients_analyzed": wait_summary.get("total_patients", 0),
                "total_locations_analyzed": wait_summary.get("total_locations", 0),
                "overall_mean_wait": wait_summary.get("overall_mean_wait", 0),
                "overall_median_wait": wait_summary.get("overall_median_wait", 0),
            },
            "bottlenecks": bottlenecks,
        }

    def report_to_html_snippet(self, report: Dict) -> str:
        """
        生成嵌入 HTML 的报告片段（用于嵌入大报告）

        Args:
            report: generate_bottleneck_report 返回的报告

        Returns:
            HTML 字符串
        """
        bottlenecks = report.get("bottlenecks", [])
        summary = report.get("summary", {})

        html = f'<div class="bottleneck-report">\n'
        html += f'<h3>堵点分析报告</h3>\n'
        html += f'<p>共检测到 <strong>{summary.get("total_bottlenecks", 0)}</strong> 个系统性堵点</p>\n'
        html += f'<table class="bottleneck-table">\n'
        html += f"<tr><th>排名</th><th>地点</th><th>平均等待(分钟)</th><th>中位等待</th><th>最大等待</th><th>异常比例</th><th>影响患者数</th></tr>\n"

        for i, b in enumerate(bottlenecks, 1):
            html += f"<tr>"
            html += f"<td>{i}</td>"
            html += f"<td>{b['location']}</td>"
            html += f"<td>{b['mean_wait']:.1f}</td>"
            html += f"<td>{b['median_wait']:.1f}</td>"
            html += f"<td>{b['max_wait']:.1f}</td>"
            html += f"<td>{b['anomaly_ratio'] * 100:.1f}%</td>"
            html += f"<td>{b['affected_patients']}</td>"
            html += f"</tr>\n"

        html += f"</table>\n</div>\n"
        return html