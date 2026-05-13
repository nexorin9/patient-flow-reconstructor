"""报告生成器单元测试"""
import json
import tempfile
import os
from datetime import datetime

import pytest

from src.models import PatientJourney, JourneyNode, ScanEvent
from src.report_generator import ReportGenerator


def make_sample_journey():
    """创建示例患者动线"""
    events = [
        ScanEvent(
            patient_id="P001",
            timestamp=datetime(2024, 1, 15, 8, 0, 0),
            location="1号楼1层门禁",
            event_type="access",
        ),
        ScanEvent(
            patient_id="P001",
            timestamp=datetime(2024, 1, 15, 8, 15, 0),
            location="2层签到机",
            event_type="checkin",
        ),
        ScanEvent(
            patient_id="P001",
            timestamp=datetime(2024, 1, 15, 8, 45, 0),
            location="CT室1",
            event_type="scan",
        ),
    ]

    journey = PatientJourney(patient_id="P001", nodes=[])
    for i, event in enumerate(events):
        node = JourneyNode(
            scan_event=event,
            is_wait_anomaly=False,
            is_time_anomaly=False,
            is_repeated_location=False
        )
        if i > 0:
            prev_time = events[i - 1].timestamp
            curr_time = event.timestamp
            node.wait_minutes = (curr_time - prev_time).total_seconds() / 60.0
        journey.nodes.append(node)

    return journey


class TestReportGenerator:
    """ReportGenerator 测试"""

    def test_init(self):
        """测试初始化"""
        rg = ReportGenerator()
        assert rg is not None
        assert rg.template_dir.name == "templates"

    def test_render_single_journey(self):
        """测试单个患者时间轴渲染"""
        rg = ReportGenerator()
        journey = make_sample_journey()
        html = rg._render_single_journey(journey)
        assert "P001" in html
        assert "timeline" in html
        assert "1号楼1层门禁" in html

    def test_render_journey_timeline(self):
        """测试患者群组时间轴渲染"""
        rg = ReportGenerator()
        journeys = [make_sample_journey()]
        html = rg.render_journey_timeline(journeys)
        assert "P001" in html
        assert "timeline" in html

    def test_render_journey_timeline_to_file(self):
        """测试时间轴保存到文件"""
        rg = ReportGenerator()
        journeys = [make_sample_journey()]
        with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False, encoding='utf-8') as f:
            output_path = f.name
        try:
            html = rg.render_journey_timeline_to_file(journeys, output_path)
            assert os.path.exists(output_path)
            with open(output_path, 'r', encoding='utf-8') as f:
                content = f.read()
            assert "P001" in content
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_render_wait_distribution(self):
        """测试等待时长分布数据"""
        rg = ReportGenerator()
        wait_stats = [
            {'location': 'CT室1', 'mean_wait': 30.0, 'anomaly_ratio': 0.1},
            {'location': 'MRI室', 'mean_wait': 45.0, 'anomaly_ratio': 0.4},
        ]
        result = rg.render_wait_distribution(wait_stats)
        data = json.loads(result)
        assert len(data) == 2
        assert data[0]['name'] == 'CT室1'
        assert data[0]['value'] == 30.0
        assert data[1]['isAnomaly'] == True  # anomaly_ratio > 0.3

    def test_render_wait_distribution_to_file(self):
        """测试等待分布数据保存到文件"""
        rg = ReportGenerator()
        wait_stats = [
            {'location': 'CT室1', 'mean_wait': 30.0, 'anomaly_ratio': 0.1},
        ]
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            output_path = f.name
        try:
            result = rg.render_wait_distribution_to_file(wait_stats, output_path)
            assert os.path.exists(output_path)
            with open(output_path, 'r', encoding='utf-8') as f:
                content = f.read()
            data = json.loads(content)
            assert data[0]['name'] == 'CT室1'
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_render_bottleneck_table(self):
        """测试堵点排名表渲染"""
        rg = ReportGenerator()
        report = {
            'bottlenecks': [
                {
                    'location': 'CT室1',
                    'mean_wait': 65.0,
                    'median_wait': 60.0,
                    'max_wait': 90.0,
                    'anomaly_ratio': 0.4,
                    'affected_patients': 10
                },
                {
                    'location': 'MRI室',
                    'mean_wait': 45.0,
                    'median_wait': 40.0,
                    'max_wait': 70.0,
                    'anomaly_ratio': 0.2,
                    'affected_patients': 5
                },
            ]
        }
        html = rg.render_bottleneck_table(report)
        assert 'CT室1' in html
        assert '65.0' in html
        assert 'systemic-bottleneck' in html  # mean_wait > 60

    def test_render_bottleneck_table_to_file(self):
        """测试堵点表保存到文件"""
        rg = ReportGenerator()
        report = {
            'bottlenecks': [
                {'location': 'CT室1', 'mean_wait': 65.0, 'median_wait': 60.0,
                 'max_wait': 90.0, 'anomaly_ratio': 0.4, 'affected_patients': 10},
            ]
        }
        with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False, encoding='utf-8') as f:
            output_path = f.name
        try:
            html = rg.render_bottleneck_table_to_file(report, output_path)
            assert os.path.exists(output_path)
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_render_full_report(self):
        """测试完整 HTML 报告生成"""
        rg = ReportGenerator()
        journeys = [make_sample_journey()]
        wait_stats = [
            {'location': 'CT室1', 'mean_wait': 30.0, 'anomaly_ratio': 0.1},
        ]
        bottleneck_report = {
            'summary': {
                'total_bottlenecks': 1,
                'total_patients_analyzed': 1,
                'total_locations_analyzed': 1,
                'overall_mean_wait': 30.0,
                'overall_median_wait': 25.0,
            },
            'bottlenecks': [
                {'location': 'CT室1', 'mean_wait': 30.0, 'median_wait': 25.0,
                 'max_wait': 50.0, 'anomaly_ratio': 0.1, 'affected_patients': 1},
            ]
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False, encoding='utf-8') as f:
            output_path = f.name
        try:
            rg.render_full_report(journeys, wait_stats, bottleneck_report, output_path)
            assert os.path.exists(output_path)
            with open(output_path, 'r', encoding='utf-8') as f:
                content = f.read()
            assert '患者动线重构' in content
            assert 'P001' in content
            assert 'echarts' in content
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_render_full_report_custom_title(self):
        """测试自定义报告标题"""
        rg = ReportGenerator()
        journeys = [make_sample_journey()]
        wait_stats = []
        bottleneck_report = {'summary': {}, 'bottlenecks': []}

        with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False, encoding='utf-8') as f:
            output_path = f.name
        try:
            rg.render_full_report(
                journeys, wait_stats, bottleneck_report, output_path,
                report_title="自定义报告标题"
            )
            with open(output_path, 'r', encoding='utf-8') as f:
                content = f.read()
            assert '自定义报告标题' in content
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)
