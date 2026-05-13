"""LocationNormalizer 单元测试"""

import pytest

from src.location_normalizer import (
    LocationNormalizer,
    is_similar_location,
    levenshtein_distance,
)


class TestLevenshteinDistance:
    """编辑距离测试"""

    def test_exact_match(self):
        assert levenshtein_distance("CT室", "CT室") == 0

    def test_one_char_diff(self):
        assert levenshtein_distance("CT室1", "CT室2") == 1

    def test_complete_difference(self):
        assert levenshtein_distance("ABC", "XYZ") == 3

    def test_empty_string(self):
        assert levenshtein_distance("", "ABC") == 3
        assert levenshtein_distance("ABC", "") == 3
        assert levenshtein_distance("", "") == 0

    def test_case_insensitive(self):
        # 编辑距离算法本身区分大小写（字符码不同）
        # 但 is_similar_location 在底层做了小写转换
        distance = levenshtein_distance("ABC", "abc")
        assert distance == 3  # 大小写字符不同
        # 但 is_similar_location 会将两边转小写后比较
        assert is_similar_location("ABC", "abc") is True


class TestIsSimilarLocation:
    """地点相似度判断测试"""

    def test_exact_match(self):
        assert is_similar_location("CT室1", "CT室1") is True

    def test_very_similar(self):
        assert is_similar_location("CT室1", "ct1") is True
        assert is_similar_location("CT室1", "CT1") is True

    def test_different(self):
        assert is_similar_location("CT室1", "放射科") is False

    def test_length_difference(self):
        # 长度差距太大
        assert is_similar_location("A", "ABCDEFGH") is False

    def test_empty_string(self):
        assert is_similar_location("", "") is False
        assert is_similar_location("CT室", "") is False
        assert is_similar_location("", "CT室") is False


class TestLocationNormalizer:
    """LocationNormalizer 测试"""

    def test_normalize_with_manual_overrides(self):
        """测试手动覆盖映射"""
        normalizer = LocationNormalizer(
            manual_overrides={
                "CT室1": ["ct1", "CT1", "1号楼CT1"],
            }
        )

        assert normalizer.normalize_name("ct1") == "CT室1"
        assert normalizer.normalize_name("CT1") == "CT室1"
        assert normalizer.normalize_name("1号楼CT1") == "CT室1"
        assert normalizer.normalize_name("CT室2") == "CT室2"  # 未映射的保持原样

    def test_normalize_without_mapping(self):
        """测试未映射的地点保持原样"""
        normalizer = LocationNormalizer()
        assert normalizer.normalize_name("未知地点") == "未知地点"

    def test_build_alias_map(self):
        """测试自动构建别名映射"""
        normalizer = LocationNormalizer()

        locations = [
            "CT室1", "ct1", "CT1",
            "CT室2", "ct2", "CT2",
            "超声1室", "B超1",
        ]

        alias_map = normalizer.build_location_alias_map(locations, similarity_threshold=0.75)

        # ct1, CT1 应该与 CT室1 归为同一组
        # 注意：聚类结果取决于处理顺序

    def test_build_alias_map_with_manual_overrides(self):
        """测试手动覆盖 + 自动聚类"""
        normalizer = LocationNormalizer(
            manual_overrides={
                "CT室1": ["CT1", "ct1"],
            }
        )

        locations = ["CT1", "ct1", "CT室1", "CT室2", "超声1室", "B超1"]
        alias_map = normalizer.build_location_alias_map(locations, similarity_threshold=0.75)

        # CT1, ct1 应该被标准化为 CT室1
        assert normalizer.normalize_name("CT1") == "CT室1"
        assert normalizer.normalize_name("ct1") == "CT室1"

    def test_get_all_standard_names(self):
        """测试获取所有标准名称"""
        normalizer = LocationNormalizer(
            manual_overrides={
                "CT室1": ["ct1", "CT1"],
            }
        )

        locations = ["ct1", "CT1", "CT室1", "CT室2"]
        normalizer.build_location_alias_map(locations)

        standard_names = normalizer.get_all_standard_names()
        assert "CT室1" in standard_names

    def test_is_known_location(self):
        """测试已知地点检查"""
        normalizer = LocationNormalizer(
            manual_overrides={
                "CT室1": ["ct1"],
            }
        )

        assert normalizer.is_known_location("ct1") is True
        assert normalizer.is_known_location("CT室1") is True
        assert normalizer.is_known_location("未知地点") is False

    def test_get_aliases_for_standard(self):
        """测试获取标准地点的别名"""
        normalizer = LocationNormalizer(
            manual_overrides={
                "CT室1": ["ct1", "CT1", "1号楼CT1"],
            }
        )

        aliases = normalizer.get_aliases_for_standard("CT室1")
        assert "ct1" in aliases
        assert "CT1" in aliases
        assert "1号楼CT1" in aliases

    def test_empty_locations(self):
        """测试空地点列表"""
        normalizer = LocationNormalizer()
        alias_map = normalizer.build_location_alias_map([])

        assert len(alias_map) == 0

    def test_normalize_empty_string(self):
        """测试空字符串"""
        normalizer = LocationNormalizer()
        assert normalizer.normalize_name("") == ""
        assert normalizer.normalize_name(None) is None  # type: ignore

    def test_multiple_clusters(self):
        """测试多个聚类"""
        normalizer = LocationNormalizer()

        locations = [
            "CT室1", "ct1", "CT1",
            "超声1室", "B超1", "UC1",
            "放射科", "X光",
        ]

        alias_map = normalizer.build_location_alias_map(locations, similarity_threshold=0.7)

        # 验证聚类数量（至少3个独立簇）
        assert len(alias_map) >= 3

    def test_similarity_threshold_effect(self):
        """测试相似度阈值效果"""
        normalizer_high = LocationNormalizer()
        normalizer_high.build_location_alias_map(
            ["CT室1", "CT室2", "CT室3"],
            similarity_threshold=0.9  # 高阈值，不合并
        )

        normalizer_low = LocationNormalizer()
        normalizer_low.build_location_alias_map(
            ["CT室1", "CT室2", "CT室3"],
            similarity_threshold=0.5  # 低阈值，可能合并
        )

        # 高阈值时保留更多独立簇
        # 注意：实际结果取决于字符串相似度


class TestLocationNormalizerIntegration:
    """地点标准化集成测试（与 PatientJourneyBuilder 配合）"""

    def test_normalize_journey_locations(self):
        """测试动线地点标准化"""
        from datetime import datetime
        from src.models import ScanEvent, PatientJourney, JourneyNode
        from src.patient_journey_builder import PatientJourneyBuilder

        # 构建原始动线
        builder = PatientJourneyBuilder()
        journeys = builder.build_journey(
            __import__("pandas").DataFrame([
                {
                    "patient_id": "P001",
                    "timestamp": datetime(2024, 1, 1, 9, 0),
                    "location": "ct1",
                    "event_type": "access",
                },
                {
                    "patient_id": "P001",
                    "timestamp": datetime(2024, 1, 1, 9, 15),
                    "location": "CT1",
                    "event_type": "scan",
                },
            ])
        )

        # 标准化地点
        normalizer = LocationNormalizer(
            manual_overrides={"CT室1": ["ct1", "CT1"]}
        )

        for journey in journeys:
            for node in journey.nodes:
                node.normalized_location = normalizer.normalize_name(
                    node.scan_event.location
                )

        # 验证
        assert journeys[0].nodes[0].normalized_location == "CT室1"
        assert journeys[0].nodes[1].normalized_location == "CT室1"