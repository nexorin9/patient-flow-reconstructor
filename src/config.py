"""列名映射配置：支持多种列名格式自动识别"""

from dataclasses import dataclass
from typing import Dict, List


@dataclass
class ColumnMapping:
    """列名映射配置"""
    standard_name: str
    aliases: List[str]


# 标准列名定义
STANDARD_COLUMNS = {
    "patient_id": "患者ID",
    "timestamp": "刷卡时间",
    "location": "刷卡地点",
    "event_type": "事件类型",
    "door_id": "门ID",
    "department": "科室",
    "checkin_type": "签到类型",
    "scan_room": "检查室",
    "scan_item": "检查项目",
    "campus_id": "院区ID",
}


# 门禁刷卡日志列名别名（多种格式兼容）
ACCESS_LOG_ALIASES = {
    "patient_id": ["patient_id", "patientid", "patient_no", "患者ID", "患者编号", "card_id", "腕带号", "cardid"],
    "timestamp": ["timestamp", "scan_time", "刷卡时间", "刷卡时刻", "time", "datetime", "dt"],
    "location": ["location", "location_name", "location_name", "刷卡地点", "地点", "door_name", "门名称", "gate", "door"],
    "door_id": ["door_id", "doorid", "门ID", "门编号", "gate_id", "gateid"],
    "campus_id": ["campus_id", "campus", "院区ID", "院区编号", "building", "楼栋"],
}

# 签到机日志列名别名
CHECKIN_LOG_ALIASES = {
    "patient_id": ["patient_id", "patientid", "patient_no", "患者ID", "患者编号", "card_id", "腕带号"],
    "timestamp": ["timestamp", "checkin_time", "签到时间", "签到时刻", "time", "datetime"],
    "department": ["department", "dept", "科室", "科室名称", "dept_name"],
    "location": ["location", "签到地点", "窗口", "counter"],
    "checkin_type": ["checkin_type", "类型", "签到类型", "visit_type"],
    "campus_id": ["campus_id", "campus", "院区ID", "院区"],
}

# 检查室扫码日志列名别名
SCAN_LOG_ALIASES = {
    "patient_id": ["patient_id", "patientid", "patient_no", "患者ID", "患者编号", "card_id", "腕带号"],
    "timestamp": ["timestamp", "scan_time", "扫码时间", "扫码时刻", "time", "datetime"],
    "scan_room": ["scan_room", "room", "检查室", "检查室名称", "room_name"],
    "location": ["location", "扫码地点", "地点"],
    "scan_item": ["scan_item", "item", "检查项目", "项目名称", "exam_type", "检查类型"],
    "campus_id": ["campus_id", "campus", "院区ID", "院区"],
}


def get_aliases_for_source(source_type: str) -> Dict[str, List[str]]:
    """根据数据源类型获取列名别名映射

    Args:
        source_type: 数据源类型（access/checkin/scan）

    Returns:
        列名别名映射字典
    """
    mapping = {
        "access": ACCESS_LOG_ALIASES,
        "checkin": CHECKIN_LOG_ALIASES,
        "scan": SCAN_LOG_ALIASES,
    }
    return mapping.get(source_type, {})