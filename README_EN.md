# Patient Wristband Scanning Workflow Reconstruction and Wait Time Analysis System

## Project Overview

Input patient wristband scan logs (access control swipes, check-in machines, examination room scans), reconstruct the actual patient journey and time distribution during hospital visits, identify systematic "bottlenecks," and output wait time anomaly reports with medical process optimization recommendations.

## Core Features

- **Multi-source Data Import**: Supports three log formats - access control swipes, check-in machines, and examination room scans
- **Journey Construction**: Links multiple scan records of the same patient chronologically into a complete journey
- **Wait Time Analysis**: Calculates wait duration at each node and identifies statistical anomalies
- **Bottleneck Detection**: Uses SPC (Statistical Process Control) methods to discover systematic bottlenecks
- **HTML Visualization Report**: Outputs interactive timelines, bar charts, and ranking tables

## Tech Stack

- Python 3.10+
- pandas >= 2.0
- rich (CLI beautification)
- Jinja2 (HTML templates)
- ECharts (visualization charts)

## Installation

```bash
pip install -r requirements.txt
```

## Quick Start

```bash
# Import data
python patient_flow_cli.py import --access data/access_log.csv --checkin data/checkin_log.csv --scan data/scan_log.csv

# Build patient journeys
python patient_flow_cli.py journey --input merged.csv --output journeys.json

# Analyze wait times
python patient_flow_cli.py wait --input journeys.json --output wait_stats.json

# Detect bottlenecks
python patient_flow_cli.py bottleneck --input wait_stats.json --output bottlenecks.json

# Generate HTML report
python patient_flow_cli.py report --input bottlenecks.json --output report.html
```

## Data Format

### Access Control Log (access_log.csv)
| Column | Description |
|--------|-------------|
| patient_id | Patient ID |
| timestamp | Scan timestamp |
| location | Scan location |
| door_id | Access door ID |

### Check-in Machine Log (checkin_log.csv)
| Column | Description |
|--------|-------------|
| patient_id | Patient ID |
| timestamp | Check-in timestamp |
| department | Department |
| checkin_type | Check-in type |

### Examination Room Scan Log (scan_log.csv)
| Column | Description |
|--------|-------------|
| patient_id | Patient ID |
| timestamp | Scan timestamp |
| exam_room | Examination room |
| exam_type | Examination type |

## Sample Data

Sample CSV files are available in the `data/` directory for testing.

## Output Examples

- `wait_stats.json` - Wait time statistics for each location
- `bottlenecks.json` - Bottleneck ranking report
- `report.html` - Interactive HTML visualization report

## CLI Tool

```bash
# View help
python patient_flow_cli.py --help

# Start HTTP server to preview report
python patient_flow_cli.py serve --port 8080
```

## License

MIT License