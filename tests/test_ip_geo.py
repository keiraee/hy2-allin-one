import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

import activity  # noqa: E402


class IpGeoTests(unittest.TestCase):
    def test_normalize_isp(self):
        self.assertEqual(activity.normalize_isp("重庆市 电信"), "电信")
        self.assertEqual(activity.normalize_isp("China Mobile Communications"), "移动")
        self.assertEqual(activity.normalize_isp("China Unicom"), "联通")
        self.assertEqual(activity.normalize_isp("中国联通"), "联通")
        self.assertEqual(activity.normalize_isp("Amazon.com, Inc."), "")

    def test_format_geo_dedupes_municipality(self):
        g = activity._format_geo_result("cn", "重庆市", "重庆市", "重庆市 电信")
        self.assertEqual(g, {"cc": "CN", "loc": "重庆", "isp": "电信", "country": "中国"})
        g2 = activity._format_geo_result("CN", "广东省", "深圳市", "中国电信")
        self.assertEqual(g2["loc"], "广东 深圳")

    def test_pconline_decodes_gb18030(self):
        payload = json.dumps(
            {"ip": "106.85.76.107", "pro": "重庆市", "city": "重庆市", "addr": "重庆市 电信", "err": ""},
            ensure_ascii=False,
        ).encode("gb18030")

        class FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return payload

        with mock.patch.object(activity.urllib.request, "urlopen", return_value=FakeResp()):
            g = activity._fetch_geo_china("106.85.76.107")
        self.assertEqual(g["loc"], "重庆")
        self.assertEqual(g["isp"], "电信")

    def test_private_and_invalid_ip_return_none(self):
        for ip in ("192.168.1.5", "127.0.0.1", "10.0.0.2", "not-an-ip", "203.0.113.9"):
            self.assertIsNone(activity.fetch_ip_geo(ip))

    def test_normalize_overseas_carrier_names(self):
        self.assertEqual(activity.normalize_isp("CNC Group CHINA169 Shanni Province Network"), "联通")
        self.assertEqual(activity.normalize_isp("CHINANET-BACKBONE"), "电信")

    def test_batch_and_concurrent_fallback_in_attach(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "geo.json"
            good = {"cc": "CN", "loc": "陕西 咸阳", "isp": "联通", "country": "中国"}
            fallback = {"cc": "CN", "loc": "陕西 西安", "isp": "联通", "country": "中国"}
            with mock.patch.object(activity, "fetch_ip_geo_batch", return_value={"123.139.61.213": good}), \
                 mock.patch.object(activity, "fetch_ip_geo", return_value=fallback):
                rows = [{"ip": "123.139.61.213"}, {"ip": "113.201.133.56"}]
                activity.attach_ip_geos(rows, "", cache_file=path, async_lookup=False)
            self.assertEqual(rows[0]["geo"], good)
            self.assertEqual(rows[1]["geo"], fallback)

    def test_old_cache_version_and_miss_are_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "geo.json"
            # 模拟旧版（v1）留下的失败 miss 缓存：升级后必须立即作废
            path.write_text(json.dumps({"123.139.61.213": {"ts": time.time(), "miss": True}}), encoding="utf-8")
            good = {"cc": "CN", "loc": "陕西 咸阳", "isp": "联通", "country": "中国"}
            with mock.patch.object(activity, "fetch_ip_geo_batch", return_value={"123.139.61.213": good}) as batch:
                rows = [{"ip": "123.139.61.213"}]
                activity.attach_ip_geos(rows, "", cache_file=path, async_lookup=False)
            batch.assert_called_once()
            self.assertEqual(rows[0]["geo"], good)

    def test_cache_hit_avoids_network_and_attaches(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "geo.json"
            expected = {"cc": "CN", "loc": "重庆", "isp": "电信", "country": ""}
            activity._store_geo_result(path, "106.85.76.107", expected)
            rows = [{"ip": "106.85.76.107"}, {"ip": "192.168.0.2"}]
            with mock.patch.object(activity, "fetch_ip_geo") as fetch:
                info = activity.attach_ip_geos(rows, "192.168.0.1", cache_file=path)
            fetch.assert_not_called()
            self.assertEqual(rows[0]["geo"], expected)
            self.assertNotIn("geo", rows[1])
            self.assertIsNone(info["egress_geo"])

    def test_async_lookup_stores_and_serves_on_next_poll(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "geo.json"
            expected = {"cc": "CN", "loc": "重庆", "isp": "电信", "country": "中国"}
            with mock.patch.object(activity, "fetch_ip_geo_batch", return_value={"106.85.76.107": expected}):
                rows1 = [{"ip": "106.85.76.107"}]
                activity.attach_ip_geos(rows1, "", cache_file=path, async_lookup=False)
                self.assertEqual(rows1[0]["geo"], expected)
                # 第二次直接走缓存，不再访问网络
                with mock.patch.object(activity, "fetch_ip_geo", side_effect=AssertionError("network")):
                    rows2 = [{"ip": "106.85.76.107"}]
                    activity.attach_ip_geos(rows2, "", cache_file=path)
                    self.assertEqual(rows2[0]["geo"], expected)

    def test_miss_is_cached_for_short_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "geo.json"
            with mock.patch.object(activity, "fetch_ip_geo_batch", return_value={}) as batch, \
                 mock.patch.object(activity, "fetch_ip_geo", return_value=None) as fetch:
                activity.attach_ip_geos([{"ip": "8.8.8.8"}], "", cache_file=path, async_lookup=False)
                rows = [{"ip": "8.8.8.8"}]
                activity.attach_ip_geos(rows, "", cache_file=path, async_lookup=False)
                fetch.assert_called_once()
                self.assertNotIn("geo", rows[0])

    def test_shanxi_sheng_is_shanxi_not_shaanxi(self):
        self.assertEqual(activity._translate_en_region("Shanxi Sheng", "")[0], "山西")
        self.assertEqual(activity._translate_en_region("Shaanxi Sheng", "")[0], "陕西")
        self.assertEqual(activity._translate_en_region("Shaanxi", "Xi’an"), ("陕西", "西安"))

    def test_sync_branch_never_returns_miss_sentinel(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "geo.json"
            # 出口 IP 是缓存的 miss，但客户端有新 IP 触发 todo 非空 → 走同步收尾分支
            activity._store_geo_result(path, "8.8.4.4", None)
            good = {"cc": "AU", "loc": "", "isp": "", "country": "澳大利亚"}
            with mock.patch.object(activity, "fetch_ip_geo_batch", return_value={"1.1.1.1": good}), \
                 mock.patch.object(activity, "fetch_ip_geo", return_value=None):
                info = activity.attach_ip_geos(
                    [{"ip": "1.1.1.1"}], "8.8.4.4", cache_file=path, async_lookup=False
                )
            self.assertIsNone(info["egress_geo"])
            json.dumps(info)  # 必须可序列化

    def test_frontend_renders_flag_badge_and_isp_dot(self):
        panel = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn("function flagNode(", panel)
        self.assertIn("function clientGeoBadge(", panel)
        self.assertIn('className:"geo-badge"', panel)
        self.assertIn('clientGeoBadge(item.geo)', panel)
        self.assertIn('data.egress_geo', panel)
        for cls in ("isp-cmcc", "isp-cu", "isp-ct"):
            self.assertIn(cls, panel)


if __name__ == "__main__":
    unittest.main()
