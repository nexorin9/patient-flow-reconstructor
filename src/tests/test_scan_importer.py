"""检查室扫码日志导入器单元测试"""

import pytest
import pandas as pd
from datetime import datetime
from src.data_importer import DataImporter


class TestScanImporter:
    """检查室扫码日志导入器测试"""

    def test_load_scan_log_basic(self, tmp_path):
        """测试基本加载"""
        csv_content = """patient_id,timestamp,scan_room,location,scan_item,campus_id
P001,2026-05-10 08:30:00,CT室1,1号楼3层CT1,胸部CT,东院
P001,2026-05-10 09:15:00,超声室2,1号楼2层超声,腹部超声,东院
P002,2026-05-10 10:00:00,放射科1,2号楼1层放射,X光胸片,西院"""
        csv_file = tmp_path / "scan_log.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        importer = DataImporter()
        df = importer.load_scan_log(str(csv_file))

        assert not df.empty
        assert len(df) == 3
        assert "patient_id" in df.columns
        assert "timestamp" in df.columns
        assert "scan_room" in df.columns
        assert df["event_type"].iloc[0] == "scan"

    def test_load_scan_log_with_aliases(self, tmp_path):
        """测试列名别名识别"""
        csv_content = """patient_no,scan_time,room,scan_item
P001,2026-05-10 08:30:00,CT室1,胸部CT
P002,2026-05-10 09:00:00,超声室,腹部超声"""
        csv_file = tmp_path / "scan_alias.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        importer = DataImporter()
        df = importer.load_scan_log(str(csv_file))

        assert not df.empty
        assert len(df) == 2
        assert "patient_id" in df.columns
        assert "timestamp" in df.columns

    def test_validate_scan_log_success(self, tmp_path):
        """测试校验成功"""
        csv_content = """patient_id,timestamp,scan_room
P001,2026-05-10 08:30:00,CT室1"""
        csv_file = tmp_path / "valid_scan.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        importer = DataImporter()
        df = importer.load_scan_log(str(csv_file))
        assert not df.empty

    def test_validate_scan_log_missing_required(self, tmp_path):
        """测试缺少必需列"""
        csv_content = """patient_id,timestamp
P001,2026-05-10 08:30:00"""
        csv_file = tmp_path / "missing_scan_room.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        importer = DataImporter()
        with pytest.raises(ValueError, match="缺少必需列"):
            importer.load_scan_log(str(csv_file))

    def test_validate_scan_log_null_timestamp(self, tmp_path):
        """测试时间戳为空"""
        csv_content = """patient_id,timestamp,scan_room
P001,,CT室1"""
        csv_file = tmp_path / "null_timestamp.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        importer = DataImporter()
        with pytest.raises(ValueError, match="时间戳为空"):
            importer.load_scan_log(str(csv_file))

    def test_file_not_found(self):
        """测试文件不存在"""
        importer = DataImporter()
        with pytest.raises(FileNotFoundError):
            importer.load_scan_log("/nonexistent/path/scan_log.csv")

    def test_empty_file(self, tmp_path):
        """测试空文件"""
        csv_file = tmp_path / "empty.csv"
        csv_file.write_text("", encoding="utf-8")

        importer = DataImporter()
        with pytest.raises(ValueError, match="CSV 文件为空"):
            importer.load_scan_log(str(csv_file))

    def test_to_standard_format(self, tmp_path):
        """测试转换为标准格式"""
        csv_content = """patient_id,timestamp,scan_room,scan_item,campus_id
P001,2026-05-10 08:30:00,CT室1,胸部CT,东院
P001,2026-05-10 09:15:00,超声室2,腹部超声,东院"""
        csv_file = tmp_path / "standard_format.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        importer = DataImporter()
        df = importer.load_scan_log(str(csv_file))
        events = importer.to_standard_format(df, source_type="scan")

        assert len(events) == 2
        assert events[0].patient_id == "P001"
        assert events[0].event_type == "scan"
        assert events[0].scan_room == "CT室1"
        assert events[0].scan_item == "胸部CT"
        assert events[0].campus_id == "东院"

    def test_timestamp_normalization(self, tmp_path):
        """测试时间戳标准化"""
        csv_content = """patient_id,timestamp,scan_room
P001,2026-05-10 08:30:00,CT室1
P002,2026-05-10 09:00:00,超声室"""
        csv_file = tmp_path / "timestamp_norm.csv"
        csv_file.write_text(csv_content, encoding="utf-8")

        importer = DataImporter()
        df = importer.load_scan_log(str(csv_file))

        assert df["timestamp"].dtype == "datetime64[ns]"
        assert not df["timestamp"].isna().any()