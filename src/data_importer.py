"""数据导入器：支持门禁刷卡、签到机、检查室扫码三种日志的导入和标准化"""

from pathlib import Path
from typing import Optional, List
import pandas as pd
from datetime import datetime

from src.column_mapper import ColumnMapper
from src.models import ScanEvent


class DataImporter:
    """数据导入器：加载并标准化各类刷卡日志"""

    def __init__(self):
        self.access_mapper = ColumnMapper("access")
        self.checkin_mapper = ColumnMapper("checkin")
        self.scan_mapper = ColumnMapper("scan")

    def load_access_log(self, filepath: str) -> pd.DataFrame:
        """
        读取门禁刷卡日志 CSV

        Args:
            filepath: CSV 文件路径

        Returns:
            标准化后的 DataFrame
        """
        path = Path(filepath)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {filepath}")

        try:
            df = pd.read_csv(filepath)
        except pd.errors.EmptyDataError:
            raise ValueError("CSV 文件为空")

        if df.empty:
            raise ValueError("CSV 文件为空")

        # 列名标准化
        df = self.access_mapper.normalize_column_names(df)

        # 时间戳标准化
        df = ColumnMapper.normalize_timestamp(df, "timestamp")

        # 校验
        df = self.validate_access_log(df)

        # 补充 event_type
        df["event_type"] = "access"

        return df

    def validate_access_log(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        门禁日志特有校验

        Args:
            df: DataFrame

        Returns:
            校验后的 DataFrame

        Raises:
            ValueError: 校验失败
        """
        # 必需列
        required = ["patient_id", "timestamp", "location"]
        missing = [col for col in required if col not in df.columns]
        if missing:
            raise ValueError(f"门禁日志缺少必需列: {missing}")

        # 门ID可空，但时间戳不能空
        null_timestamp = df["timestamp"].isna().sum()
        if null_timestamp > 0:
            raise ValueError(f"门禁日志有 {null_timestamp} 条时间戳为空")

        null_location = df["location"].isna().sum()
        if null_location > 0:
            raise ValueError(f"门禁日志有 {null_location} 条地点为空")

        return df

    def to_standard_format(self, df: pd.DataFrame, source_type: str = "access") -> List[ScanEvent]:
        """
        将 DataFrame 转换为标准 ScanEvent 格式

        Args:
            df: 标准化后的 DataFrame
            source_type: 数据源类型

        Returns:
            ScanEvent 列表
        """
        events = []
        for _, row in df.iterrows():
            try:
                # Determine location based on source type
                if source_type == "scan":
                    location = str(row.get("location", "")) if pd.notna(row.get("location")) else str(row.get("scan_room", "")) if pd.notna(row.get("scan_room")) else ""
                elif source_type == "checkin":
                    location = str(row.get("department", "")) if pd.notna(row.get("department")) else str(row.get("location", "")) if pd.notna(row.get("location")) else ""
                else:
                    location = str(row.get("location", "")) if pd.notna(row.get("location")) else ""

                event = ScanEvent(
                    patient_id=str(row.get("patient_id", "")),
                    timestamp=row["timestamp"],
                    location=location,
                    event_type=row.get("event_type", source_type),
                    door_id=row.get("door_id") if pd.notna(row.get("door_id")) else None,
                    department=str(row.get("department")) if pd.notna(row.get("department")) else None,
                    checkin_type=row.get("checkin_type") if pd.notna(row.get("checkin_type")) else None,
                    scan_room=row.get("scan_room") if pd.notna(row.get("scan_room")) else None,
                    scan_item=row.get("scan_item") if pd.notna(row.get("scan_item")) else None,
                    campus_id=row.get("campus_id") if pd.notna(row.get("campus_id")) else None,
                )
                events.append(event)
            except Exception:
                continue  # 跳过无效行
        return events

    def load_checkin_log(self, filepath: str) -> pd.DataFrame:
        """
        读取签到机日志 CSV

        Args:
            filepath: CSV 文件路径

        Returns:
            标准化后的 DataFrame
        """
        path = Path(filepath)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {filepath}")

        try:
            df = pd.read_csv(filepath)
        except pd.errors.EmptyDataError:
            raise ValueError("CSV 文件为空")

        if df.empty:
            raise ValueError("CSV 文件为空")

        df = self.checkin_mapper.normalize_column_names(df)
        df = ColumnMapper.normalize_timestamp(df, "timestamp")
        df = self.validate_checkin_log(df)
        df["event_type"] = "checkin"

        return df

    def validate_checkin_log(self, df: pd.DataFrame) -> pd.DataFrame:
        """签到机日志特有校验"""
        required = ["patient_id", "timestamp", "department"]
        missing = [col for col in required if col not in df.columns]
        if missing:
            raise ValueError(f"签到机日志缺少必需列: {missing}")

        null_timestamp = df["timestamp"].isna().sum()
        if null_timestamp > 0:
            raise ValueError(f"签到机日志有 {null_timestamp} 条时间戳为空")

        null_department = df["department"].isna().sum()
        if null_department > 0:
            raise ValueError(f"签到机日志有 {null_department} 条科室为空")

        return df

    def load_scan_log(self, filepath: str) -> pd.DataFrame:
        """
        读取检查室扫码日志 CSV

        Args:
            filepath: CSV 文件路径

        Returns:
            标准化后的 DataFrame
        """
        path = Path(filepath)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {filepath}")

        try:
            df = pd.read_csv(filepath)
        except pd.errors.EmptyDataError:
            raise ValueError("CSV 文件为空")

        if df.empty:
            raise ValueError("CSV 文件为空")

        df = self.scan_mapper.normalize_column_names(df)
        df = ColumnMapper.normalize_timestamp(df, "timestamp")
        df = self.validate_scan_log(df)
        df["event_type"] = "scan"

        return df

    def validate_scan_log(self, df: pd.DataFrame) -> pd.DataFrame:
        """检查室扫码日志特有校验"""
        required = ["patient_id", "timestamp", "scan_room"]
        missing = [col for col in required if col not in df.columns]
        if missing:
            raise ValueError(f"检查室日志缺少必需列: {missing}")

        null_timestamp = df["timestamp"].isna().sum()
        if null_timestamp > 0:
            raise ValueError(f"检查室日志有 {null_timestamp} 条时间戳为空")

        return df

    def load_all(
        self,
        access_path: Optional[str] = None,
        checkin_path: Optional[str] = None,
        scan_path: Optional[str] = None,
    ) -> pd.DataFrame:
        """
        联合加载三个数据源

        Args:
            access_path: 门禁日志路径
            checkin_path: 签到机日志路径
            scan_path: 检查室日志路径

        Returns:
            合并后的统一 DataFrame
        """
        dfs = []
        if access_path:
            df = self.load_access_log(access_path)
            dfs.append(df)
        if checkin_path:
            df = self.load_checkin_log(checkin_path)
            dfs.append(df)
        if scan_path:
            df = self.load_scan_log(scan_path)
            dfs.append(df)

        if not dfs:
            raise ValueError("没有提供任何数据文件")

        return pd.concat(dfs, ignore_index=True)

    def merge_all_scans(self, access_df: pd.DataFrame, checkin_df: pd.DataFrame, scan_df: pd.DataFrame) -> pd.DataFrame:
        """
        合并三个 DataFrame 为统一数据集

        Args:
            access_df: 门禁 DataFrame
            checkin_df: 签到机 DataFrame
            scan_df: 检查室 DataFrame

        Returns:
            合并后的 DataFrame，按 patient_id + timestamp 排序
        """
        dfs = []
        if access_df is not None and not access_df.empty:
            dfs.append(access_df)
        if checkin_df is not None and not checkin_df.empty:
            dfs.append(checkin_df)
        if scan_df is not None and not scan_df.empty:
            dfs.append(scan_df)

        if not dfs:
            raise ValueError("没有有效数据")

        merged = pd.concat(dfs, ignore_index=True)

        # 排序
        if "patient_id" in merged.columns and "timestamp" in merged.columns:
            merged = merged.sort_values(["patient_id", "timestamp"])

        return merged