# 患者腕带扫码动线重构与等待时间分析系统

## 项目简介

输入患者腕带扫码日志（门禁刷卡、签到机、检查室扫码），重构患者在院就医的真实动线和时间分布，发现系统性「堵点」，输出等待时间异常报告和就医流程优化建议。

## 核心功能

- **多源数据导入**：支持门禁刷卡、签到机、检查室扫码三种日志格式
- **动线构建**：将同一患者多次刷卡记录按时序串联成完整动线
- **等待时间分析**：计算各节点等待时长，识别统计异常
- **堵点检测**：用 SPC（统计过程控制）方法发现系统性瓶颈
- **HTML 可视化报告**：输出可交互的时间轴、柱状图、排名表

## 技术栈

- Python 3.10+
- pandas >= 2.0
- rich（CLI 美化）
- Jinja2（HTML 模板）
- ECharts（可视化图表）

## 安装

```bash
pip install -r requirements.txt
```

## 快速开始

```bash
# 导入数据
python patient_flow_cli.py import --access data/access_log.csv --checkin data/checkin_log.csv --scan data/scan_log.csv

# 构建动线
python patient_flow_cli.py journey --input merged.csv --output journeys.json

# 分析等待时间
python patient_flow_cli.py wait --input journeys.json --output wait_stats.json

# 检测堵点
python patient_flow_cli.py bottleneck --input wait_stats.json --output bottlenecks.json

# 生成 HTML 报告
python patient_flow_cli.py report --input bottlenecks.json --output report.html
```

## 数据格式

### 门禁刷卡日志（access_log.csv）
| 列名 | 说明 |
|------|------|
| patient_id | 患者ID |
| timestamp | 刷卡时间 |
| location | 刷卡地点 |
| door_id | 门禁ID |

### 签到机日志（checkin_log.csv）
| 列名 | 说明 |
|------|------|
| patient_id | 患者ID |
| timestamp | 签到时间 |
| department | 科室 |
| checkin_type | 签到类型 |

### 检查室扫码日志（scan_log.csv）
| 列名 | 说明 |
|------|------|
| patient_id | 患者ID |
| timestamp | 扫码时间 |
| exam_room | 检查室 |
| exam_type | 检查类型 |

## 示例数据

`data/` 目录下有示例 CSV 文件，可用于测试。

## 输出示例

- `wait_stats.json` - 各地点等待时间统计
- `bottlenecks.json` - 堵点排名报告
- `report.html` - 可交互 HTML 可视化报告

## 命令行工具

```bash
# 查看帮助
python patient_flow_cli.py --help

# 启动 HTTP 服务器预览报告
python patient_flow_cli.py serve --port 8080
```

## 许可证

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |