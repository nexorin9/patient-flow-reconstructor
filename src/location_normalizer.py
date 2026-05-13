"""地点名称标准化：将同一物理地点的不同表述归一化"""

from typing import Dict, List, Optional, Tuple


# 手动标准化映射表（可在 config.py 中覆盖）
DEFAULT_LOCATION_ALIASES: Dict[str, List[str]] = {
    "CT室1": ["CT室1", "ct1", "CT1", "1号楼CT1", "1号楼CT室1", "CT机房1"],
    "CT室2": ["CT室2", "ct2", "CT2", "1号楼CT2", "1号楼CT室2", "CT机房2"],
    "超声1室": ["超声1室", "B超1", "B超室1", "超声室1", "UC1", "US1"],
    "超声2室": ["超声2室", "B超2", "B超室2", "超声室2", "UC2", "US2"],
    "放射科": ["放射科", "X光室", "X-ray", "DR室", "放射"],
    "门诊入口": ["门诊入口", "正门", "主入口", "东门入口", "西门入口"],
    "内科签到": ["内科签到", "内科分诊", "内科候诊"],
    "外科签到": ["外科签到", "外科分诊", "外科候诊"],
}


def levenshtein_distance(s1: str, s2: str) -> int:
    """计算两个字符串的编辑距离"""
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)

    if len(s2) == 0:
        return len(s1)

    previous_row = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row

    return previous_row[-1]


def is_similar_location(name1: str, name2: str, threshold: float = 0.75) -> bool:
    """
    判断两个地点名称是否相似（基于编辑距离）

    Args:
        name1: 地点名称1
        name2: 地点名称2
        threshold: 相似度阈值（0-1），默认0.75

    Returns:
        是否相似
    """
    # 空字符串检查（在任何匹配之前）
    if not name1 or not name2:
        return False

    # 完全匹配
    if name1 == name2:
        return True

    # 长度差距太大（超过50%差异）直接否定
    max_len = max(len(name1), len(name2))
    min_len = min(len(name1), len(name2))
    if min_len / max_len < 0.5:
        return False

    # 计算编辑距离相似度
    distance = levenshtein_distance(name1.lower(), name2.lower())
    max_len = max(len(name1), len(name2))
    similarity = 1.0 - (distance / max_len)

    return similarity >= threshold


class LocationNormalizer:
    """地点名称标准化器"""

    def __init__(self, manual_overrides: Optional[Dict[str, List[str]]] = None):
        """
        初始化标准化器

        Args:
            manual_overrides: 手动覆盖映射表，格式 {"标准名": ["别名1", "别名2", ...]}
        """
        self._manual_overrides: Dict[str, List[str]] = manual_overrides or {}
        self._alias_map: Dict[str, str] = {}  # 别名 -> 标准名
        self._standard_names: List[str] = []
        self._built = False

    def build_location_alias_map(
        self,
        all_locations: List[str],
        similarity_threshold: float = 0.75,
    ) -> Dict[str, List[str]]:
        """
        从现有数据中自动发现相似地点名（编辑距离）

        Args:
            all_locations: 所有地点名称列表
            similarity_threshold: 相似度阈值（默认0.75）

        Returns:
            标准名 -> 别名列表 的映射
        """
        unique_locations = list(set(all_locations))
        clusters: List[List[str]] = []

        # 手动覆盖优先级最高
        used_locations = set()
        for standard, aliases in self._manual_overrides.items():
            for alias in aliases:
                if alias in unique_locations:
                    used_locations.add(alias)
            clusters.append([standard] + aliases)
            self._standard_names.append(standard)

        # 自动聚类剩余地点
        for location in unique_locations:
            if location in used_locations:
                continue

            # 尝试加入现有簇
            added = False
            for cluster in clusters:
                # 检查是否与簇中任一成员相似
                representative = cluster[-1]  # 用最新加入的作为代表
                if is_similar_location(location, representative, similarity_threshold):
                    cluster.append(location)
                    used_locations.add(location)
                    added = True
                    break

            if not added:
                # 创建新簇
                clusters.append([location])
                used_locations.add(location)

        # 构建别名映射表
        self._alias_map.clear()
        for cluster in clusters:
            standard = cluster[0]
            self._standard_names.append(standard)
            for alias in cluster:
                if alias != standard:
                    self._alias_map[alias] = standard

        # 构建返回结果
        result = {}
        for cluster in clusters:
            result[cluster[0]] = cluster

        self._built = True
        return result

    def normalize_name(self, location: str) -> str:
        """
        地点名称映射标准化

        Args:
            location: 原始地点名称

        Returns:
            标准化后的地点名称
        """
        if not location:
            return location

        # 优先使用手动映射
        if location in self._alias_map:
            return self._alias_map[location]

        # 检查手动覆盖（精确匹配）
        for standard, aliases in self._manual_overrides.items():
            if location in aliases:
                return standard

        return location

    def get_standard_name(self, location: str) -> str:
        """获取地点的标准名称（与 normalize_name 相同）"""
        return self.normalize_name(location)

    def get_all_standard_names(self) -> List[str]:
        """获取所有标准名称"""
        return list(set(self._standard_names))

    def is_known_location(self, location: str) -> bool:
        """检查是否是已知地点（已标准化或未标准化）"""
        if location in self._alias_map:
            return True
        if location in self._standard_names:
            return True
        # 检查手动覆盖中的别名
        for standard, aliases in self._manual_overrides.items():
            if location in aliases or location == standard:
                return True
        return False

    def get_aliases_for_standard(self, standard_name: str) -> List[str]:
        """获取某个标准地点的所有别名"""
        return self._manual_overrides.get(standard_name, [])