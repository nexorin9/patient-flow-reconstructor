"""门禁刷卡日志导入器测试"""

import pytest
import pandas as pd
from datetime import datetime
from pathlib import Path
import tempfile
import os

from src.data_importer import DataImporter


class TestAccessImporter:
    """门禁日志导入器测试"""

    def setup_method(self):
        """每个测试方法前创建临时文件"""
        self.importer = DataImporter()
        self.temp_dir = tempfile.mkdtemp()

    def teardown_method(self):
        """清理临时文件"""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _create_access_csv(self, content: str) -> str:
        """创建临时 CSV 文件"""
        path = os.path.join(self.temp_dir, "access.csv")
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path

    def test_load_access_log_basic(self):
        """测试基本门禁日志导入"""
        csv_content = """patient_id,timestamp,location,door_id
P001,2026-05-10 08:30:00,1号楼大门,Door-A
P001,2026-05-10 08:45:00,2号楼CT室,Door-B
P002,2026-05-10 09:00:00,1号楼大门,Door-A"""
        path = self._create_access_csv(csv_content)
        df = self.importer.load_access_log(path)
        assert len(df) == 3
        assert "patient_id" in df.columns
        assert "timestamp" in df.columns
        assert "event_type" in df.columns
        assert all(df["event_type"] == "access")

    def test_load_access_log_with_aliases(self):
        """测试列名别名识别（patient_no, scan_time 等）"""
        csv_content = """patient_no,scan_time,刷卡地点,门编号
P003,2026-05-10 10:00:00,3号楼大门,Door-C
P003,2026-05-10 10:15:00,放射科,Door-D"""
        path = self._create_access_csv(csv_content)
        df = self.importer.load_access_log(path)
        assert len(df) == 2
        assert "patient_id" in df.columns
        assert "timestamp" in df.columns

    def test_validate_access_log_missing_required_column(self):
        """测试缺少必需列"""
        csv_content = """patient_id,location
P001,1号楼大门"""
        path = self._create_access_csv(csv_content)
        with pytest.raises(ValueError, match="缺少必需列"):
            self.importer.load_access_log(path)

    def test_validate_access_log_empty_timestamp(self):
        """测试时间戳为空"""
        csv_content = """patient_id,timestamp,location,door_id
P001,,1号楼大门,Door-A
P001,2026-05-10 08:45:00,2号楼CT室,Door-B"""
        path = self._create_access_csv(csv_content)
        with pytest.raises(ValueError, match="时间戳为空"):
            self.importer.load_access_log(path)

    def test_validate_access_log_empty_location(self):
        """测试地点为空"""
        csv_content = """patient_id,timestamp,location,door_id
P001,2026-05-10 08:30:00,,Door-A
P001,2026-05-10 08:45:00,2号楼CT室,Door-B"""
        path = self._create_access_csv(csv_content)
        with pytest.raises(ValueError, match="地点为空"):
            self.importer.load_access_log(path)

    def test_to_standard_format(self):
        """测试转换为标准 ScanEvent 格式"""
        csv_content = """patient_id,timestamp,location,door_id,campus_id
P001,2026-05-10 08:30:00,1号楼大门,Door-A,Campus-1"""
        path = self._create_access_csv(csv_content)
        df = self.importer.load_access_log(path)
        events = self.importer.to_standard_format(df, "access")
        assert len(events) == 1
        assert events[0].patient_id == "P001"
        assert events[0].location == "1号楼大门"
        assert events[0].event_type == "access"

    def test_file_not_found(self):
        """测试文件不存在"""
        with pytest.raises(FileNotFoundError):
            self.importer.load_access_log("nonexistent.csv")

    def test_empty_file(self):
        """测试空文件"""
        path = self._create_access_csv("")
        with pytest.raises(ValueError, match="CSV 文件为空"):
            self.importer.load_access_log(path)