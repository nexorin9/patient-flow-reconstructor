"""患者动线构建引擎：将刷卡记录按时序排列，构建单个患者的就医动线"""

from datetime import datetime
from typing import Dict, List, Optional

import pandas as pd

from src.models import JourneyNode, PatientJourney, ScanEvent


class PatientJourneyBuilder:
    """患者动线构建器"""

    def __init__(self):
        self._journeys: Dict[str, PatientJourney] = {}

    def build_journey(self, merged_df: pd.DataFrame) -> List[PatientJourney]:
        """
        从合并后的 DataFrame 构建所有患者动线

        Args:
            merged_df: 合并后的统一 DataFrame，需包含 patient_id, timestamp, location, event_type 列

        Returns:
            PatientJourney 列表
        """
        if merged_df.empty:
            return []

        if "patient_id" not in merged_df.columns:
            raise ValueError("merged_df 必须包含 patient_id 列")

        # 按患者分组
        patient_groups = self.group_by_patient(merged_df)

        # 构建每个患者的动线
        journeys = []
        for patient_id, group_df in patient_groups.items():
            # 按时序排序
            sorted_scans = self.sort_scans_by_time(group_df)
            # 构建动线
            journey = self.build_single_journey(patient_id, sorted_scans)
            journeys.append(journey)
            self._journeys[patient_id] = journey

        return journeys

    def group_by_patient(self, merged_df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
        """
        按 patient_id 分组

        Args:
            merged_df: 合并后的 DataFrame

        Returns:
            Dict[patient_id, DataFrame] 分组后的数据
        """
        if "patient_id" not in merged_df.columns:
            raise ValueError("merged_df 必须包含 patient_id 列")

        patient_groups = {}
        for patient_id, group_df in merged_df.groupby("patient_id"):
            patient_groups[patient_id] = group_df

        return patient_groups

    def sort_scans_by_time(self, scans_list: pd.DataFrame) -> List[ScanEvent]:
        """
        组内按时序排序，并转换为 ScanEvent 列表

        Args:
            scans_list: 单个患者的刷卡记录 DataFrame

        Returns:
            按时间排序的 ScanEvent 列表
        """
        # 确保按时间排序
        if "timestamp" not in scans_list.columns:
            raise ValueError("scans_list 必须包含 timestamp 列")

        sorted_df = scans_list.sort_values("timestamp")

        events = []
        for _, row in sorted_df.iterrows():
            try:
                event = self._row_to_scan_event(row)
                events.append(event)
            except Exception:
                continue  # 跳过无效行

        return events

    def _row_to_scan_event(self, row: pd.Series) -> ScanEvent:
        """将 DataFrame 行转换为 ScanEvent"""
        return ScanEvent(
            patient_id=str(row.get("patient_id", "")),
            timestamp=row["timestamp"],
            location=str(row.get("location", "")),
            event_type=str(row.get("event_type", "access")),
            door_id=row.get("door_id") if pd.notna(row.get("door_id")) else None,
            department=str(row.get("department")) if pd.notna(row.get("department")) else None,
            checkin_type=row.get("checkin_type") if pd.notna(row.get("checkin_type")) else None,
            scan_room=row.get("scan_room") if pd.notna(row.get("scan_room")) else None,
            scan_item=row.get("scan_item") if pd.notna(row.get("scan_item")) else None,
            campus_id=row.get("campus_id") if pd.notna(row.get("campus_id")) else None,
        )

    def build_single_journey(self, patient_id: str, sorted_scans: List[ScanEvent]) -> PatientJourney:
        """
        构建单个患者的动线

        Args:
            patient_id: 患者ID
            sorted_scans: 按时间排序的 ScanEvent 列表

        Returns:
            PatientJourney 对象
        """
        journey = PatientJourney(patient_id=patient_id)

        # 设置 campus_id（如果所有事件一致的话）
        campus_ids = set(s.campus_id for s in sorted_scans if s.campus_id)
        if len(campus_ids) == 1:
            journey.campus_id = campus_ids.pop()

        # 添加节点
        for scan_event in sorted_scans:
            node = JourneyNode(scan_event=scan_event)
            journey.add_node(node)

        return journey

    def get_journey(self, patient_id: str) -> Optional[PatientJourney]:
        """获取指定患者的动线"""
        return self._journeys.get(patient_id)

    def add_derived_fields(self, journeys: List[PatientJourney]) -> List[PatientJourney]:
        """
        为所有动线添加派生字段（等待时长、异常标记）

        Args:
            journeys: PatientJourney 列表

        Returns:
            添加派生字段后的 PatientJourney 列表
        """
        for journey in journeys:
            self.calculate_inter_arrival(journey)
            self.flag_time_anomaly(journey)
            self.flag_repeated_location(journey)

        return journeys

    def calculate_inter_arrival(self, journey: PatientJourney) -> None:
        """
        计算相邻节点之间的等待时长（分钟）

        Args:
            journey: PatientJourney 对象，会原地修改
        """
        if len(journey.nodes) < 2:
            return

        for i in range(1, len(journey.nodes)):
            prev_timestamp = journey.nodes[i - 1].scan_event.timestamp
            curr_timestamp = journey.nodes[i].scan_event.timestamp

            delta = curr_timestamp - prev_timestamp
            wait_minutes = delta.total_seconds() / 60.0

            journey.nodes[i].wait_minutes = wait_minutes

    def flag_time_anomaly(self, journey: PatientJourney) -> None:
        """
        标记时间倒流节点（下一个时间 < 上一个时间）

        Args:
            journey: PatientJourney 对象，会原地修改
        """
        if len(journey.nodes) < 2:
            return

        for i in range(1, len(journey.nodes)):
            prev_timestamp = journey.nodes[i - 1].scan_event.timestamp
            curr_timestamp = journey.nodes[i].scan_event.timestamp

            if curr_timestamp < prev_timestamp:
                journey.nodes[i].is_time_anomaly = True

    def flag_repeated_location(self, journey: PatientJourney, threshold_minutes: float = 5.0) -> None:
        """
        标记重复地点节点（同一地点出现两次且间隔 < threshold_minutes）

        Args:
            journey: PatientJourney 对象，会原地修改
            threshold_minutes: 重复判定的时间阈值（默认5分钟）
        """
        if len(journey.nodes) < 2:
            return

        location_last_idx: Dict[str, int] = {}
        location_last_time: Dict[str, datetime] = {}

        for i, node in enumerate(journey.nodes):
            location = node.normalized_location or node.scan_event.location

            if location in location_last_idx:
                last_time = location_last_time[location]
                curr_time = node.scan_event.timestamp
                delta = curr_time - last_time
                delta_minutes = delta.total_seconds() / 60.0

                if delta_minutes < threshold_minutes:
                    journey.nodes[i].is_repeated_location = True

            location_last_idx[location] = i
            location_last_time[location] = node.scan_event.timestamp

    def get_all_journeys(self) -> List[PatientJourney]:
        """获取所有已构建的动线"""
        return list(self._journeys.values())