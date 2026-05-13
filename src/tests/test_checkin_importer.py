"""签到机日志导入器测试"""

import pytest
import pandas as pd
from datetime import datetime
from pathlib import Path
import tempfile
import os

from src.data_importer import DataImporter


class TestCheckinImporter:
    """签到机日志导入器测试"""

    def setup_method(self):
        """每个测试方法前创建临时文件"""
        self.importer = DataImporter()
        self.temp_dir = tempfile.mkdtemp()

    def teardown_method(self):
        """清理临时文件"""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _create_checkin_csv(self, content: str) -> str:
        """创建临时 CSV 文件"""
        path = os.path.join(self.temp_dir, "checkin.csv")
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path

    def test_load_checkin_log_basic(self):
        """测试基本签到机日志导入"""
        csv_content = """patient_id,timestamp,department,location
P001,2026-05-10 08:30:00,内科,一楼签到台
P001,2026-05-10 09:00:00,放射科,二楼签到台
P002,2026-05-10 09:30:00,内科,一楼签到台"""
        path = self._create_checkin_csv(csv_content)
        df = self.importer.load_checkin_log(path)
        assert len(df) == 3
        assert "patient_id" in df.columns
        assert "timestamp" in df.columns
        assert "department" in df.columns
        assert "event_type" in df.columns
        assert all(df["event_type"] == "checkin")

    def test_load_checkin_log_with_aliases(self):
        """测试列名别名识别（dept, checkin_time 等）"""
        csv_content = """patient_no,checkin_time,科室,签到地点
P003,2026-05-10 10:00:00,外科,三楼签到台
P003,2026-05-10 10:30:00,内科,一楼签到台"""
        path = self._create_checkin_csv(csv_content)
        df = self.importer.load_checkin_log(path)
        assert len(df) == 2
        assert "patient_id" in df.columns
        assert "timestamp" in df.columns
        assert "department" in df.columns

    def test_validate_checkin_log_missing_required_column(self):
        """测试缺少必需列"""
        csv_content = """patient_id,location
P001,一楼签到台"""
        path = self._create_checkin_csv(csv_content)
        with pytest.raises(ValueError, match="缺少必需列"):
            self.importer.load_checkin_log(path)

    def test_validate_checkin_log_empty_timestamp(self):
        """测试时间戳为空"""
        csv_content = """patient_id,timestamp,department
P001,,内科
P001,2026-05-10 09:00:00,放射科"""
        path = self._create_checkin_csv(csv_content)
        with pytest.raises(ValueError, match="时间戳为空"):
            self.importer.load_checkin_log(path)

    def test_to_standard_format_checkin(self):
        """测试签到日志转换为标准 ScanEvent 格式"""
        csv_content = """patient_id,timestamp,department,location,checkin_type,campus_id
P001,2026-05-10 08:30:00,内科,一楼签到台,初诊,Campus-1"""
        path = self._create_checkin_csv(csv_content)
        df = self.importer.load_checkin_log(path)
        events = self.importer.to_standard_format(df, "checkin")
        assert len(events) == 1
        assert events[0].patient_id == "P001"
        assert events[0].department == "内科"
        assert events[0].event_type == "checkin"
        assert events[0].checkin_type == "初诊"
        assert events[0].campus_id == "Campus-1"

    def test_file_not_found(self):
        """测试文件不存在"""
        with pytest.raises(FileNotFoundError):
            self.importer.load_checkin_log("nonexistent.csv")

    def test_empty_file(self):
        """测试空文件"""
        path = self._create_checkin_csv("")
        with pytest.raises(ValueError, match="CSV 文件为空"):
            self.importer.load_checkin_log(path)

    def test_checkin_type_enum(self):
        """测试签到类型字段存在"""
        csv_content = """patient_id,timestamp,department,checkin_type
P001,2026-05-10 08:30:00,内科,复诊
P001,2026-05-10 09:00:00,放射科,初诊"""
        path = self._create_checkin_csv(csv_content)
        df = self.importer.load_checkin_log(path)
        assert "checkin_type" in df.columns
        assert df.iloc[0]["checkin_type"] == "复诊"
        assert df.iloc[1]["checkin_type"] == "初诊"

    def test_load_checkin_log_with_scan_room(self):
        """测试签到日志包含检查室字段（跨数据源场景）"""
        csv_content = """patient_id,timestamp,department,location,scan_room
P001,2026-05-10 08:30:00,内科,一楼签到台,CT-1
P001,2026-05-10 09:00:00,放射科,二楼签到台,DR-1"""
        path = self._create_checkin_csv(csv_content)
        df = self.importer.load_checkin_log(path)
        assert len(df) == 2
        # scan_room 应被保留
        assert "scan_room" in df.columns or df.iloc[0].get("scan_room") is not None