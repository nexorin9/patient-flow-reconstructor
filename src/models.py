"""数据模型定义：ScanEvent 和 PatientJourney"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional


@dataclass
class ScanEvent:
    """单次刷卡事件"""
    patient_id: str
    timestamp: datetime
    location: str
    event_type: str  # access, checkin, scan
    door_id: Optional[str] = None
    department: Optional[str] = None
    checkin_type: Optional[str] = None
    scan_room: Optional[str] = None
    scan_item: Optional[str] = None
    campus_id: Optional[str] = None

    def __post_init__(self):
        """类型验证"""
        if not self.patient_id:
            raise ValueError("patient_id cannot be empty")
        if not self.timestamp:
            raise ValueError("timestamp cannot be empty")
        if not self.location:
            raise ValueError("location cannot be empty")
        if self.event_type not in ("access", "checkin", "scan"):
            raise ValueError(f"event_type must be one of access, checkin, scan, got {self.event_type}")


@dataclass
class JourneyNode:
    """患者动线节点（包含派生字段）"""
    scan_event: ScanEvent
    wait_minutes: Optional[float] = None  # 与上一个节点的时间差（分钟）
    is_time_anomaly: bool = False  # 时间倒流异常
    is_repeated_location: bool = False  # 重复地点异常
    is_wait_anomaly: bool = False  # 等待时间异常（SPC）
    normalized_location: Optional[str] = None  # 标准化后的地点名称


@dataclass
class PatientJourney:
    """单个患者的完整动线"""
    patient_id: str
    nodes: List[JourneyNode] = field(default_factory=list)
    campus_id: Optional[str] = None

    def add_node(self, node: JourneyNode):
        """添加动线节点"""
        self.nodes.append(node)

    def get_locations(self) -> List[str]:
        """获取所有地点（按顺序）"""
        return [node.scan_event.location for node in self.nodes]

    def get_timestamps(self) -> List[datetime]:
        """获取所有时间戳（按顺序）"""
        return [node.scan_event.timestamp for node in self.nodes]

    def get_total_duration_minutes(self) -> Optional[float]:
        """获取总时长（分钟）"""
        if len(self.nodes) < 2:
            return None
        delta = self.nodes[-1].scan_event.timestamp - self.nodes[0].scan_event.timestamp
        return delta.total_seconds() / 60.0

    def get_anomaly_count(self) -> int:
        """获取异常节点数量"""
        return sum(1 for node in self.nodes if node.is_time_anomaly or node.is_repeated_location or node.is_wait_anomaly)