"""HTML 报告生成器：患者动线时间轴、等待时长分布柱状图、堵点排名表"""

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from src.models import PatientJourney

# 简单的 Jinja2 替代：直接用 Python 字符串模板（避免额外依赖）
# 如果需要更复杂的模板，可以使用 jinja2


class ReportGenerator:
    """HTML 报告生成器"""

    def __init__(self, template_dir: Optional[str] = None):
        """
        Args:
            template_dir: 模板目录路径，默认为 templates/
        """
        self.template_dir = Path(template_dir) if template_dir else Path("templates")
        self._load_template()

    def _load_template(self):
        """加载 HTML 模板"""
        template_path = self.template_dir / "patient_flow_report.html"
        if template_path.exists():
            with open(template_path, "r", encoding="utf-8") as f:
                self._template = f.read()
        else:
            self._template = self._get_default_template()

    def _get_default_template(self) -> str:
        """获取默认 HTML 模板"""
        return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ report_title }}</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        {{ css_styles }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>{{ report_title }}</h1>
            <p class="subtitle">生成时间：{{ generated_at }}</p>
            <div class="summary-info">
                <span>患者总数：{{ total_patients }}</span>
                <span>地点总数：{{ total_locations }}</span>
                <span>异常节点：{{ anomaly_count }}</span>
            </div>
        </header>

        <nav class="toc">
            <h2>目录</h2>
            <ul>
                <li><a href="#timeline">患者动线时间轴</a></li>
                <li><a href="#distribution">等待时长分布</a></li>
                <li><a href="#bottlenecks">堵点排名</a></li>
            </ul>
        </nav>

        <section id="timeline">
            <h2>患者动线时间轴</h2>
            <div class="timeline-container">
                {{ timeline_content }}
            </div>
        </section>

        <section id="distribution">
            <h2>等待时长分布</h2>
            <div id="wait-chart" style="width:100%;height:400px;"></div>
        </section>

        <section id="bottlenecks">
            <h2>堵点排名</h2>
            {{ bottleneck_table }}
        </section>
    </div>

    <script>
        {{ js_scripts }}
    </script>
</body>
</html>"""

    def _get_default_css(self) -> str:
        """获取默认 CSS 样式"""
        return """
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            background: #f5f5f5;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
        }
        header {
            background: linear-gradient(135deg, #1a73e8 0%, #0d47a1 100%);
            color: white;
            padding: 30px;
            border-radius: 8px;
            margin-bottom: 30px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }
        header h1 {
            font-size: 28px;
            margin-bottom: 10px;
        }
        .subtitle {
            font-size: 14px;
            opacity: 0.9;
        }
        .summary-info {
            margin-top: 15px;
            display: flex;
            gap: 20px;
            font-size: 14px;
        }
        .summary-info span {
            background: rgba(255,255,255,0.2);
            padding: 5px 12px;
            border-radius: 4px;
        }
        nav.toc {
            background: white;
            padding: 20px;
            border-radius: 8px;
            margin-bottom: 30px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        }
        nav.toc h2 {
            font-size: 18px;
            margin-bottom: 10px;
            color: #1a73e8;
        }
        nav.toc ul {
            list-style: none;
            display: flex;
            gap: 20px;
        }
        nav.toc a {
            color: #1a73e8;
            text-decoration: none;
        }
        nav.toc a:hover {
            text-decoration: underline;
        }
        section {
            background: white;
            padding: 25px;
            border-radius: 8px;
            margin-bottom: 30px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        }
        section h2 {
            font-size: 20px;
            margin-bottom: 20px;
            color: #333;
            border-bottom: 2px solid #1a73e8;
            padding-bottom: 10px;
        }
        .timeline-container {
            overflow-x: auto;
            padding: 10px 0;
        }
        .timeline {
            display: flex;
            align-items: flex-start;
            min-height: 120px;
            padding: 20px 10px;
        }
        .timeline-item {
            display: flex;
            flex-direction: column;
            align-items: center;
            min-width: 100px;
            max-width: 150px;
            position: relative;
        }
        .timeline-item::before {
            content: '';
            position: absolute;
            top: 25px;
            left: 50%;
            width: 100%;
            height: 2px;
            background: #ddd;
        }
        .timeline-item:last-child::before {
            display: none;
        }
        .timeline-dot {
            width: 16px;
            height: 16px;
            border-radius: 50%;
            background: #1a73e8;
            border: 3px solid white;
            box-shadow: 0 0 0 2px #1a73e8;
            z-index: 1;
            position: relative;
        }
        .timeline-dot.anomaly {
            background: #ea4335;
            box-shadow: 0 0 0 2px #ea4335;
        }
        .timeline-dot.repeated {
            background: #fbbc04;
            box-shadow: 0 0 0 2px #fbbc04;
        }
        .timeline-content {
            margin-top: 8px;
            text-align: center;
            padding: 8px;
            background: #f8f9fa;
            border-radius: 4px;
            font-size: 12px;
        }
        .timeline-location {
            font-weight: 600;
            color: #333;
            margin-bottom: 4px;
        }
        .timeline-time {
            color: #666;
            font-size: 11px;
        }
        .timeline-wait {
            color: #ea4335;
            font-size: 11px;
            margin-top: 4px;
        }
        .patient-timeline {
            margin-bottom: 30px;
            padding-bottom: 20px;
            border-bottom: 1px solid #eee;
        }
        .patient-timeline:last-child {
            border-bottom: none;
        }
        .patient-header {
            font-weight: 600;
            color: #1a73e8;
            margin-bottom: 15px;
            font-size: 14px;
        }
        .bottleneck-table {
            width: 100%;
            border-collapse: collapse;
        }
        .bottleneck-table th {
            background: #f8f9fa;
            padding: 12px;
            text-align: left;
            font-weight: 600;
            color: #333;
            border-bottom: 2px solid #1a73e8;
        }
        .bottleneck-table td {
            padding: 12px;
            border-bottom: 1px solid #eee;
        }
        .bottleneck-table tr.systemic-bottleneck {
            background: #fce8e6;
        }
        .bottleneck-table tr:hover {
            background: #f1f3f4;
        }
        .rank-badge {
            display: inline-block;
            width: 24px;
            height: 24px;
            line-height: 24px;
            text-align: center;
            border-radius: 50%;
            background: #1a73e8;
            color: white;
            font-size: 12px;
            font-weight: 600;
        }
        .rank-badge.top {
            background: #ea4335;
        }
        """

    def _get_default_js(self) -> str:
        """获取默认 JS 脚本"""
        return """
        document.addEventListener('DOMContentLoaded', function() {
            // 等待 ECharts 加载
            if (typeof echarts === 'undefined') {
                console.warn('ECharts not loaded, charts will not be rendered');
                return;
            }

            // 渲染等待时长分布图
            var waitChartDom = document.getElementById('wait-chart');
            if (waitChartDom) {
                var waitChart = echarts.init(waitChartDom);
                var chartData = window.waitChartData || [];
                var option = {
                    tooltip: {
                        trigger: 'axis',
                        axisPointer: { type: 'shadow' },
                        formatter: function(params) {
                            var data = params[0];
                            return data.name + '<br/>' +
                                   '平均等待: ' + data.value + ' 分钟';
                        }
                    },
                    grid: {
                        left: '3%',
                        right: '4%',
                        bottom: '3%',
                        containLabel: true
                    },
                    xAxis: {
                        type: 'category',
                        data: chartData.map(function(d) { return d.name; }),
                        axisLabel: {
                            rotate: 45,
                            interval: 0,
                            formatter: function(value) {
                                return value.length > 10 ? value.substring(0, 10) + '...' : value;
                            }
                        }
                    },
                    yAxis: {
                        type: 'value',
                        name: '平均等待时长 (分钟)',
                        nameTextStyle: {
                            padding: [0, 0, 0, 40]
                        }
                    },
                    series: [{
                        name: '平均等待',
                        type: 'bar',
                        data: chartData.map(function(d) {
                            return {
                                value: d.value,
                                itemStyle: {
                                    color: d.isAnomaly ? '#ea4335' : '#1a73e8'
                                }
                            };
                        }),
                        label: {
                            show: true,
                            position: 'top',
                            formatter: '{c}'
                        },
                        barWidth: '50%'
                    }]
                };
                waitChart.setOption(option);

                // 响应窗口大小变化
                window.addEventListener('resize', function() {
                    waitChart.resize();
                });
            }
        });
        """

    def render_journey_timeline(
        self, journeys: List[PatientJourney], output_path: Optional[str] = None
    ) -> str:
        """
        渲染患者群组时间轴 HTML

        Args:
            journeys: PatientJourney 列表
            output_path: 输出文件路径（可选）

        Returns:
            HTML 字符串
        """
        html_parts = []

        # 限制显示的患者数量（避免 HTML 过长）
        displayJourneys = journeys[:20]

        for journey in displayJourneys:
            html_parts.append(self._render_single_journey(journey))

        timeline_html = '\n'.join(html_parts)

        if output_path:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(timeline_html)

        return timeline_html

    def _render_single_journey(self, journey: PatientJourney) -> str:
        """渲染单个患者的时间轴"""
        nodes_html = []
        for i, node in enumerate(journey.nodes):
            # 确定节点样式
            dot_class = 'timeline-dot'
            if node.is_wait_anomaly:
                dot_class += ' anomaly'
            elif node.is_repeated_location:
                dot_class += ' repeated'

            # 格式化时间
            scan_time = node.scan_event.timestamp.strftime('%H:%M:%S')

            # 等待时长显示
            wait_html = ''
            if node.wait_minutes is not None:
                wait_html = f'<div class="timeline-wait">等待 {node.wait_minutes:.1f} 分钟</div>'

            # 节点颜色编码
            location = node.normalized_location or node.scan_event.location

            node_html = f'''
            <div class="timeline-item">
                <div class="{dot_class}"></div>
                <div class="timeline-content">
                    <div class="timeline-location">{location}</div>
                    <div class="timeline-time">{scan_time}</div>
                    {wait_html}
                </div>
            </div>'''
            nodes_html.append(node_html)

        # 患者头部
        patient_html = f'''
        <div class="patient-timeline">
            <div class="patient-header">患者 ID: {journey.patient_id} (共 {len(journey.nodes)} 个节点)</div>
            <div class="timeline">
                {"".join(nodes_html)}
            </div>
        </div>'''
        return patient_html

    def render_wait_distribution(
        self,
        wait_stats: list,
        output_path: Optional[str] = None
    ) -> str:
        """
        生成等待时长分布数据的 JSON（供 ECharts 使用）

        Args:
            wait_stats: 等待统计数据列表
            output_path: 输出文件路径（可选）

        Returns:
            JSON 字符串
        """
        chart_data = []
        for stat in wait_stats:
            chart_data.append({
                'name': stat.get('location', ''),
                'value': round(stat.get('mean_wait', 0), 1),
                'isAnomaly': stat.get('anomaly_ratio', 0) > 0.3
            })

        result = json.dumps(chart_data, ensure_ascii=False)

        if output_path:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(result)

        return result

    def render_bottleneck_table(
        self, bottleneck_report: Dict, output_path: Optional[str] = None
    ) -> str:
        """
        生成堵点排名 HTML 表格

        Args:
            bottleneck_report: 堵点报告字典
            output_path: 输出文件路径（可选）

        Returns:
            HTML 字符串
        """
        bottlenecks = bottleneck_report.get('bottlenecks', [])

        rows_html = []
        for i, b in enumerate(bottlenecks, 1):
            rank_class = 'rank-badge'
            if i <= 3:
                rank_class += ' top'

            row_class = ''
            if b.get('mean_wait', 0) > 60:
                row_class = 'systemic-bottleneck'

            rows_html.append(f'''
            <tr class="{row_class}">
                <td><span class="{rank_class}">{i}</span></td>
                <td>{b.get('location', '')}</td>
                <td>{b.get('mean_wait', 0):.1f}</td>
                <td>{b.get('median_wait', 0):.1f}</td>
                <td>{b.get('max_wait', 0):.1f}</td>
                <td>{b.get('anomaly_ratio', 0) * 100:.1f}%</td>
                <td>{b.get('affected_patients', 0)}</td>
            </tr>''')

        table_html = f'''
        <table class="bottleneck-table">
            <thead>
                <tr>
                    <th>排名</th>
                    <th>地点</th>
                    <th>平均等待(分钟)</th>
                    <th>中位等待</th>
                    <th>最大等待</th>
                    <th>异常比例</th>
                    <th>影响患者数</th>
                </tr>
            </thead>
            <tbody>
                {"".join(rows_html)}
            </tbody>
        </table>'''

        if output_path:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(table_html)

        return table_html

    def render_full_report(
        self,
        journeys: List[PatientJourney],
        wait_stats: list,
        bottleneck_report: Dict,
        output_path: str,
        report_title: str = "患者动线重构与等待时间分析报告"
    ):
        """
        合并生成完整 HTML 报告

        Args:
            journeys: PatientJourney 列表
            wait_stats: 等待统计数据列表
            bottleneck_report: 堵点报告字典
            output_path: 输出文件路径
            report_title: 报告标题
        """
        # 生成各部分内容
        timeline_content = self.render_journey_timeline(journeys)
        chart_data = self.render_wait_distribution(wait_stats)
        bottleneck_table = self.render_bottleneck_table(bottleneck_report)

        # 生成汇总信息
        total_patients = len(set(j.patient_id for j in journeys))
        total_locations = len(set(
            n.normalized_location or n.scan_event.location
            for j in journeys for n in j.nodes
        ))
        anomaly_count = sum(1 for j in journeys for n in j.nodes if n.is_wait_anomaly)

        # 渲染完整 HTML
        html = self._template.replace('{{ report_title }}', report_title)
        html = html.replace('{{ generated_at }}', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        html = html.replace('{{ total_patients }}', str(total_patients))
        html = html.replace('{{ total_locations }}', str(total_locations))
        html = html.replace('{{ anomaly_count }}', str(anomaly_count))
        html = html.replace('{{ timeline_content }}', timeline_content)
        html = html.replace('{{ bottleneck_table }}', bottleneck_table)

        # 注入 CSS
        if '{{ css_styles }}' in html:
            html = html.replace('{{ css_styles }}', self._get_default_css())

        # 注入 JS
        js = self._get_default_js()
        # 注入图表数据
        chart_data_js = f'window.waitChartData = {chart_data};'
        html = html.replace('{{ js_scripts }}', chart_data_js + js)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html)

    def render_journey_timeline_to_file(
        self, journeys: List[PatientJourney], output_path: str
    ) -> str:
        """
        渲染患者群组时间轴并保存到文件（便捷方法）

        Args:
            journeys: PatientJourney 列表
            output_path: 输出文件路径

        Returns:
            HTML 字符串
        """
        return self.render_journey_timeline(journeys, output_path)

    def render_wait_distribution_to_file(
        self, wait_stats: list, output_path: str
    ) -> str:
        """
        生成等待时长分布数据并保存到文件（便捷方法）

        Args:
            wait_stats: 等待统计数据列表
            output_path: 输出文件路径

        Returns:
            JSON 字符串
        """
        return self.render_wait_distribution(wait_stats, output_path)

    def render_bottleneck_table_to_file(
        self, bottleneck_report: Dict, output_path: str
    ) -> str:
        """
        生成堵点排名表格并保存到文件（便捷方法）

        Args:
            bottleneck_report: 堵点报告字典
            output_path: 输出文件路径

        Returns:
            HTML 字符串
        """
        return self.render_bottleneck_table(bottleneck_report, output_path)