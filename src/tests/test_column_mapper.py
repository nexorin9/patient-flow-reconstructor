"""列名映射器单元测试"""

import pytest
import pandas as pd
from src.column_mapper import ColumnMapper


class TestColumnMapper:
    """测试ColumnMapper类的各种功能"""

    def test_detect_columns_access_log(self):
        """测试门禁日志列名识别"""
        df = pd.DataFrame({
            "patient_no": ["P001", "P002"],
            "scan_time": ["2026-05-10 08:00", "2026-05-10 08:05"],
            "gate": ["1号楼大门", "2号楼大门"],
        })
        mapper = ColumnMapper("access")
        detected = mapper.detect_columns(df)

        assert detected["patient_id"] == "patient_no"
        assert detected["timestamp"] == "scan_time"
        assert detected["location"] == "gate"

    def test_detect_columns_checkin_log(self):
        """测试签到机日志列名识别"""
        df = pd.DataFrame({
            "患者ID": ["P001", "P002"],
            "签到时间": ["2026-05-10 08:00", "2026-05-10 08:05"],
            "科室": ["内科", "外科"],
        })
        mapper = ColumnMapper("checkin")
        detected = mapper.detect_columns(df)

        assert detected["patient_id"] == "患者ID"
        assert detected["timestamp"] == "签到时间"
        assert detected["department"] == "科室"

    def test_detect_columns_scan_log(self):
        """测试检查室扫码日志列名识别"""
        df = pd.DataFrame({
            "card_id": ["P001", "P002"],
            "扫码时间": ["2026-05-10 08:00", "2026-05-10 08:05"],
            "检查室": ["CT1", "CT2"],
            "检查项目": ["CT", "超声"],
        })
        mapper = ColumnMapper("scan")
        detected = mapper.detect_columns(df)

        assert detected["patient_id"] == "card_id"
        assert detected["timestamp"] == "扫码时间"
        assert detected["scan_room"] == "检查室"
        assert detected["scan_item"] == "检查项目"

    def test_normalize_column_names(self):
        """测试列名标准化"""
        df = pd.DataFrame({
            "patient_no": ["P001", "P002"],
            "scan_time": ["2026-05-10 08:00", "2026-05-10 08:05"],
            "door_name": ["大门", "侧门"],
        })
        mapper = ColumnMapper("access")
        normalized = mapper.normalize_column_names(df)

        assert "patient_id" in normalized.columns
        assert "timestamp" in normalized.columns
        assert "location" in normalized.columns
        assert "patient_no" not in normalized.columns

    def test_normalize_timestamp(self):
        """测试时间戳标准化"""
        df = pd.DataFrame({
            "timestamp": ["2026-05-10 08:00", "2026-05-10 08:05", "invalid"],
        })
        result = ColumnMapper.normalize_timestamp(df, "timestamp")

        assert result["timestamp"].dtype == "datetime64[ns]"
        assert pd.isna(result["timestamp"].iloc[2])  # 无效时间被设为NaT

    def test_add_missing_columns(self):
        """测试添加缺失列"""
        df = pd.DataFrame({"patient_id": ["P001"]})
        result = ColumnMapper.add_missing_columns(df, ["location", "timestamp"])

        assert "location" in result.columns
        assert "timestamp" in result.columns
        assert result["location"].iloc[0] is None

    def test_missing_required_columns_no_match(self):
        """测试当没有任何列匹配时，返回原始DataFrame（不抛出异常）"""
        df = pd.DataFrame({
            "name": ["test"],  # 没有匹配到任何标准列名
        })
        mapper = ColumnMapper("access")
        result = mapper.normalize_column_names(df)
        # 没有任何匹配时，返回原始DataFrame（不报错）
        assert result.equals(df)

    def test_no_match_returns_original(self):
        """测试没有匹配时返回原始DataFrame"""
        df = pd.DataFrame({
            "xxx": ["a", "b"],
            "yyy": ["2026-05-10", "2026-05-10"],
        })
        mapper = ColumnMapper("access")
        result = mapper.normalize_column_names(df)
        # 没有匹配到必需列时，返回原始DataFrame
        assert result.equals(df)


class TestColumnMapperEdgeCases:
    """边界情况测试"""

    def test_empty_dataframe(self):
        """测试空DataFrame"""
        df = pd.DataFrame()
        mapper = ColumnMapper("access")
        # 空DataFrame不应该崩溃
        detected = mapper.detect_columns(df)
        assert detected == {}

    def test_duplicate_column_names(self):
        """测试重复列名（取第一个匹配）"""
        df = pd.DataFrame({
            "patient_id": ["P001"],
            "patientid": ["P002"],  # 重复的别名
        })
        mapper = ColumnMapper("access")
        detected = mapper.detect_columns(df)
        # 应该只匹配第一个
        assert "patient_id" in detected

    def test_chinese_column_names(self):
        """测试中文列名识别"""
        df = pd.DataFrame({
            "患者编号": ["P001"],
            "刷卡时间": ["2026-05-10"],
            "刷卡地点": ["CT室"],
        })
        mapper = ColumnMapper("access")
        detected = mapper.detect_columns(df)

        assert detected["patient_id"] == "患者编号"
        assert detected["timestamp"] == "刷卡时间"
        assert detected["location"] == "刷卡地点"