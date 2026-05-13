"""CSV列名自动识别引擎：将不同格式的列名映射为标准名称"""

from typing import Dict, List, Optional, Tuple
import pandas as pd
from src.config import get_aliases_for_source, STANDARD_COLUMNS


class ColumnMapper:
    """列名映射器：根据数据源类型自动识别并标准化列名"""

    def __init__(self, source_type: str):
        """
        Args:
            source_type: 数据源类型（access/checkin/scan）
        """
        self.source_type = source_type
        self.aliases = get_aliases_for_source(source_type)
        self._column_map: Dict[str, str] = {}  # 原始列名 -> 标准列名

    def detect_columns(self, df: pd.DataFrame) -> Dict[str, str]:
        """
        自动检测DataFrame列名并映射为标准列名

        Args:
            df: 原始DataFrame

        Returns:
            映射字典 {标准列名: 原始列名}，即新列名 -> 旧列名
        """
        self._column_map = {}
        df_columns = set(df.columns)

        for std_name, alias_list in self.aliases.items():
            for alias in alias_list:
                if alias in df_columns:
                    self._column_map[std_name] = alias  # std_name是标准列名，alias是原始列名
                    break

        return self._column_map

    def normalize_column_names(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        将DataFrame列名标准化

        Args:
            df: 原始DataFrame

        Returns:
            列名标准化后的DataFrame（保留原始列顺序）
        """
        detected = self.detect_columns(df)
        if not detected:
            return df

        # 重命名列：original -> standard（pandas rename 格式：old_name -> new_name）
        rename_map = {orig: std for std, orig in detected.items()}
        df_normalized = df.rename(columns=rename_map)

        # 检查必需列（location 对 checkin 类型不是必需列）
        self._validate_required_columns(df_normalized)

        return df_normalized

    def _validate_required_columns(self, df: pd.DataFrame) -> None:
        """验证必需列是否存在"""
        if self.source_type == "checkin":
            required = ["patient_id", "timestamp", "department"]
        elif self.source_type == "scan":
            # scan 类型可以用 scan_room 或 location 作为地点
            required = ["patient_id", "timestamp"]
            has_location = "location" in df.columns or "scan_room" in df.columns
            if not has_location:
                required.append("location")  # fallback to location requirement
        else:
            required = ["patient_id", "timestamp", "location"]
        missing = [col for col in required if col not in df.columns]
        if missing:
            raise ValueError(
                f"缺少必需列: {missing}，请检查CSV文件格式。"
            )

    def get_detected_mapping(self) -> Dict[str, str]:
        """获取当前检测到的映射关系"""
        return self._column_map.copy()

    @staticmethod
    def normalize_timestamp(df: pd.DataFrame, timestamp_col: str = "timestamp") -> pd.DataFrame:
        """
        标准化时间戳列

        Args:
            df: DataFrame
            timestamp_col: 时间戳列名

        Returns:
            时间戳已转换为datetime的DataFrame
        """
        df = df.copy()
        if timestamp_col in df.columns:
            df[timestamp_col] = pd.to_datetime(df[timestamp_col], errors="coerce")
        return df

    @staticmethod
    def add_missing_columns(df: pd.DataFrame, columns: List[str]) -> pd.DataFrame:
        """
        为DataFrame添加缺失的列（填充None）

        Args:
            df: DataFrame
            columns: 需要添加的列名列表

        Returns:
            添加缺失列后的DataFrame
        """
        df = df.copy()
        for col in columns:
            if col not in df.columns:
                df[col] = None
        return df