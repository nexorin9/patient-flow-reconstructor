"""CLI 命令行工具单元测试"""
import json
import sys
import os
from io import StringIO
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

# 确保导入路径正确
sys.path.insert(0, str(Path(__file__).parent.parent))

from patient_flow_cli import (
    cmd_import, cmd_journey, cmd_wait, cmd_bottleneck, cmd_report, cmd_serve,
    main
)


class MockArgs:
    """模拟命令行参数"""
    def __init__(self, **kwargs):
        self.access = kwargs.get('access', 'dummy_access.csv')
        self.checkin = kwargs.get('checkin', 'dummy_checkin.csv')
        self.scan = kwargs.get('scan', 'dummy_scan.csv')
        self.output = kwargs.get('output', None)
        self.report = kwargs.get('report', 'dummy_report.html')
        self.port = kwargs.get('port', 8080)
        self.verbose = kwargs.get('verbose', False)


class TestCmdImport:
    """测试 import 命令"""

    @patch('patient_flow_cli.DataImporter')
    def test_import_success(self, mock_importer_class):
        """测试导入成功"""
        mock_instance = MagicMock()
        mock_df = MagicMock()
        mock_df.__len__ = lambda self: 100
        mock_instance.load_all.return_value = mock_df
        mock_importer_class.return_value = mock_instance

        args = MockArgs()
        result = cmd_import(args)

        mock_instance.load_all.assert_called_once()
        assert result is mock_df

    @patch('patient_flow_cli.DataImporter')
    def test_import_with_custom_output(self, mock_importer_class):
        """测试自定义输出路径"""
        mock_instance = MagicMock()
        mock_df = MagicMock()
        mock_df.__len__ = lambda self: 50
        mock_instance.load_all.return_value = mock_df
        mock_importer_class.return_value = mock_instance

        args = MockArgs(output='custom_output.csv')
        # to_csv 被调用时不应抛出异常（验证输出路径正确）
        mock_df.to_csv = MagicMock()
        result = cmd_import(args)
        mock_df.to_csv.assert_called_with('custom_output.csv', index=False)


class TestCmdJourney:
    """测试 journey 命令"""

    @patch('patient_flow_cli.DataImporter')
    @patch('patient_flow_cli.PatientJourneyBuilder')
    def test_journey_success(self, mock_builder_class, mock_importer_class):
        """测试动线构建成功"""
        # Mock importer
        mock_importer = MagicMock()
        mock_df = MagicMock()
        mock_importer.load_all.return_value = mock_df
        mock_importer_class.return_value = mock_importer

        # Mock journey builder
        mock_journey = MagicMock()
        mock_journey.patient_id = "P001"
        mock_journey.scans = []
        mock_journey.derived = {}
        mock_builder = MagicMock()
        mock_builder.build_journey.return_value = [mock_journey]
        mock_builder_class.return_value = mock_builder

        args = MockArgs()
        with patch('builtins.open', MagicMock()):
            with patch('json.dump') as mock_json:
                result = cmd_journey(args)

        mock_builder.build_journey.assert_called_once()


class TestCmdWait:
    """测试 wait 命令"""

    @patch('patient_flow_cli.DataImporter')
    @patch('patient_flow_cli.PatientJourneyBuilder')
    @patch('patient_flow_cli.WaitTimeAnalyzer')
    def test_wait_success(self, mock_analyzer_class, mock_builder_class, mock_importer_class):
        """测试等待时间计算成功"""
        mock_importer = MagicMock()
        mock_df = MagicMock()
        mock_importer.load_all.return_value = mock_df
        mock_importer_class.return_value = mock_importer

        mock_builder = MagicMock()
        mock_builder.build_journey.return_value = []
        mock_builder_class.return_value = mock_builder

        mock_analyzer = MagicMock()
        mock_stats = MagicMock()
        mock_stats.__len__ = lambda self: 7
        mock_stats.to_csv = MagicMock()
        mock_analyzer.calculate_wait_by_location.return_value = mock_stats
        mock_analyzer_class.return_value = mock_analyzer

        args = MockArgs()
        result = cmd_wait(args)

        mock_analyzer.calculate_wait_by_location.assert_called_once()


class TestCmdBottleneck:
    """测试 bottleneck 命令"""

    @patch('patient_flow_cli.DataImporter')
    @patch('patient_flow_cli.PatientJourneyBuilder')
    @patch('patient_flow_cli.WaitTimeAnalyzer')
    @patch('patient_flow_cli.BottleneckDetector')
    def test_bottleneck_success(self, mock_detector_class, mock_analyzer_class, mock_builder_class, mock_importer_class):
        """测试堵点检测成功"""
        mock_importer = MagicMock()
        mock_df = MagicMock()
        mock_importer.load_all.return_value = mock_df
        mock_importer_class.return_value = mock_importer

        mock_builder = MagicMock()
        mock_builder.build_journey.return_value = []
        mock_builder_class.return_value = mock_builder

        mock_analyzer = MagicMock()
        mock_analyzer.calculate_wait_by_location.return_value = MagicMock()
        mock_analyzer_class.return_value = mock_analyzer

        mock_detector = MagicMock()
        mock_detector.detect_systemic_bottleneck.return_value = []
        mock_detector.generate_bottleneck_report.return_value = {"bottlenecks": []}
        mock_detector_class.return_value = mock_detector

        args = MockArgs()
        with patch('builtins.open', MagicMock()):
            result = cmd_bottleneck(args)

        mock_detector.detect_systemic_bottleneck.assert_called_once()


class TestCmdReport:
    """测试 report 命令"""

    @patch('patient_flow_cli.DataImporter')
    @patch('patient_flow_cli.PatientJourneyBuilder')
    @patch('patient_flow_cli.WaitTimeAnalyzer')
    @patch('patient_flow_cli.BottleneckDetector')
    @patch('patient_flow_cli.ReportGenerator')
    def test_report_success(self, mock_gen_class, mock_detector_class, mock_analyzer_class, mock_builder_class, mock_importer_class):
        """测试 HTML 报告生成成功"""
        mock_importer = MagicMock()
        mock_df = MagicMock()
        mock_importer.load_all.return_value = mock_df
        mock_importer_class.return_value = mock_importer

        mock_builder = MagicMock()
        mock_builder.build_journey.return_value = []
        mock_builder_class.return_value = mock_builder

        mock_analyzer = MagicMock()
        mock_analyzer.calculate_wait_by_location.return_value = MagicMock()
        mock_analyzer_class.return_value = mock_analyzer

        mock_detector = MagicMock()
        mock_detector.detect_systemic_bottleneck.return_value = []
        mock_detector.generate_bottleneck_report.return_value = {"bottlenecks": []}
        mock_detector_class.return_value = mock_detector

        mock_gen = MagicMock()
        mock_gen_class.return_value = mock_gen

        args = MockArgs()
        result = cmd_report(args)

        mock_gen.render_full_report.assert_called_once()


class TestCmdServe:
    """测试 serve 命令"""

    def test_serve_with_missing_report(self):
        """测试服务启动（报告不存在）"""
        args = MockArgs(report='nonexistent.html')
        with pytest.raises(SystemExit) as exc_info:
            cmd_serve(args)
        assert exc_info.value.code == 1


class TestMain:
    """测试 main 函数"""

    @patch('sys.argv', ['patient_flow_cli', '--help'])
    def test_main_help(self):
        """测试 --help 参数"""
        with pytest.raises(SystemExit) as exc_info:
            main()
        assert exc_info.value.code == 0