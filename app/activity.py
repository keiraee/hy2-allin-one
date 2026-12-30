#!/usr/bin/env python3
"""User activity tracking: connect-log parsing, client IPs, live streams, sites, and history series."""
from __future__ import annotations

import csv
import ipaddress
import json
import re
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

for _cand in (
    str(Path(__file__).resolve().parent) if "__file__" in globals() else "",
    "/usr/local/lib/hy2-aio",
    str(Path.cwd() / "app"),
):
    if _cand and _cand not in sys.path and (Path(_cand) / "common.py").is_file():
        sys.path.insert(0, _cand)

from common import atomic_json, counter_delta


USERNAME_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,32}")
TRAFFIC_HISTORY_DAYS = 7
DEST_MAX_PER_USER = 80
CLIENT_IP_MAX = 8
CLIENT_ADDR_KEYS = ("addr", "client_addr", "remote_addr", "src_addr")

# IP 归属缓存：IP 段归属几个月才变一次，成功结果缓存 30 天；
# 查失败只缓存 5 分钟，避免一次网络抖动后重启服务才恢复。
GEO_CACHE_FILE = Path("/var/lib/hy2-aio/ip-geo-cache.json")
GEO_SUCCESS_TTL = 30 * 86400
GEO_FAILURE_TTL = 300
# 缓存格式版本：换主源 / 修地名格式时 +1，旧缓存（含旧 miss 与英文地名）自动作废重查
GEO_CACHE_VERSION = 3
GEO_BATCH_URL = "http://ip-api.com/batch?lang=zh-CN&fields=status,countryCode,country,regionName,city,isp,query"
_GEO_LOCK = threading.Lock()
_GEO_MISS = object()
_GEO_PENDING: set[str] = set()
GEO_ISP_NAMES = ("电信", "移动", "联通", "广电", "铁通")
COUNTRY_ZH_BY_CC = {
    "US": "美国", "SG": "新加坡", "JP": "日本", "HK": "中国香港", "TW": "中国台湾",
    "KR": "韩国", "GB": "英国", "DE": "德国", "FR": "法国", "CA": "加拿大", "AU": "澳大利亚",
    "NL": "荷兰", "RU": "俄罗斯", "IN": "印度", "BR": "巴西", "CN": "中国",
}
LOG_ISO_RE = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?"
)


def canonical_username(name: str, users: Optional[dict[str, Any]] = None) -> str:
    text = str(name or "").strip()
    if not text:
        return text
    roster = users if isinstance(users, dict) else {}
    if text in roster:
        return text
    lowered = text.casefold()
    aliases = [key for key in roster if str(key).casefold() == lowered]
    if len(aliases) == 1:
        return str(aliases[0])
    return text


def mapping_get_ci(
    mapping: Any, username: str, users: Optional[dict[str, Any]] = None
) -> Any:
    if not isinstance(mapping, dict):
        return None
    if username in mapping:
        return mapping[username]
    roster = users if isinstance(users, dict) else {}
    lowered = str(username).casefold()
    aliases = [key for key in roster if str(key).casefold() == lowered]
    if len(aliases) != 1:
        return None
    found = None
    hits = 0
    for key, value in mapping.items():
        if str(key).casefold() == lowered:
            found = value
            hits += 1
    return found if hits == 1 else None


def nested_bucket_ci(
    mapping: Any, username: str, users: Optional[dict[str, Any]] = None
) -> dict[str, Any]:
    if not isinstance(mapping, dict):
        return {}
    roster = users if isinstance(users, dict) else {}
    lowered = str(username).casefold()
    aliases = [key for key in roster if str(key).casefold() == lowered]
    keys = [username] if username in mapping else []
    if len(aliases) == 1:
        keys = [key for key in mapping if str(key).casefold() == lowered]
        if username in keys:
            keys = [username] + [key for key in keys if key != username]
    merged: dict[str, Any] = {}
    for key in keys:
        value = mapping.get(key)
        if not isinstance(value, dict):
            continue
        for inner_key, inner_value in value.items():
            if inner_key not in merged:
                merged[inner_key] = inner_value
    return merged


def split_host_port(addr: str) -> tuple[str, str]:
    text = str(addr or "").strip()
    if not text:
        return "", ""
    if text.startswith("["):
        end = text.find("]")
        if end == -1:
            return text.strip("[]"), ""
        host = text[1:end]
        rest = text[end + 1 :]
        return host, rest[1:] if rest.startswith(":") else ""
    if text.count(":") == 1:
        host, port = text.rsplit(":", 1)
        if port.isdigit():
            return host, port
    return text, ""


def is_ip_host(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


MULTI_TLDS = {
    "co.uk",
    "org.uk",
    "ac.uk",
    "gov.uk",
    "com.au",
    "net.au",
    "org.au",
    "com.cn",
    "net.cn",
    "org.cn",
    "gov.cn",
    "edu.cn",
    "com.hk",
    "com.tw",
    "com.sg",
    "co.jp",
    "ne.jp",
    "or.jp",
    "ac.jp",
}


def root_host(host: str) -> str:
    text = str(host or "").strip().lower().strip(".")
    if not text:
        return ""
    if is_ip_host(text):
        return text
    parts = [item for item in text.split(".") if item]
    if len(parts) <= 2:
        return text
    tail2 = ".".join(parts[-2:])
    if tail2 in MULTI_TLDS and len(parts) >= 3:
        return ".".join(parts[-3:])
    return tail2


def stream_client_addr(stream: dict[str, Any]) -> str:
    if not isinstance(stream, dict):
        return ""
    for key in CLIENT_ADDR_KEYS:
        raw = str(stream.get(key) or "").strip()
        if raw:
            return raw
    return ""


def parse_hysteria_connect_line(line: str) -> Optional[tuple[str, str]]:
    text = str(line or "").strip()
    lowered = text.lower()
    if not (
        "client connected" in lowered
        or "client disconnected" in lowered
        or "tcp error" in lowered
    ):
        return None
    user = ""
    addr = ""
    start = text.find("{")
    blob = text[start:] if start != -1 else ""
    if blob:
        try:
            obj = json.loads(blob)
        except Exception:
            obj = None
        if isinstance(obj, dict):
            user = str(obj.get("id") or "").strip()
            addr = str(obj.get("addr") or "").strip()
        if not user or not addr:
            addr_m = re.search(r'"addr"\s*:\s*"([^"]+)"', blob)
            id_m = re.search(r'"id"\s*:\s*"([^"]+)"', blob)
            if addr_m:
                addr = addr or addr_m.group(1).strip()
            if id_m:
                user = user or id_m.group(1).strip()
    if user and addr:
        return user, addr
    return None


def session_stats_from_logs(
    log_lines: list[str], username: str, users: Optional[dict[str, Any]] = None
) -> dict[str, Any]:
    opens: dict[str, datetime] = {}
    durations: list[int] = []
    last_by_ip: dict[str, int] = {}
    for line in log_lines or []:
        text = str(line or "")
        lowered = text.lower()
        if "tcp error" in lowered and "client connected" not in lowered:
            continue
        parsed = parse_hysteria_connect_line(text)
        if not parsed or canonical_username(parsed[0], users) != username:
            continue
        stamp = parse_history_time(stamp_from_log_line(text, ""))
        if stamp is None:
            continue
        addr = parsed[1]
        host, _port = split_host_port(addr)
        if "client disconnected" in lowered:
            start = opens.pop(addr, None)
            if start is None and host:
                start = next(
                    (opens.pop(key) for key in list(opens) if key.startswith(host + ":") or key == host),
                    None,
                )
            if start is not None:
                seconds = max(0, int((stamp - start).total_seconds()))
                durations.append(seconds)
                if host:
                    last_by_ip[host] = seconds
        elif "client connected" in lowered:
            opens[addr] = stamp
    now = datetime.now(timezone.utc)
    open_seconds = 0
    for addr, start in opens.items():
        host, _port = split_host_port(addr)
        seconds = max(0, int((now - start).total_seconds()))
        open_seconds += 1
        if host and host not in last_by_ip:
            last_by_ip[host] = seconds
    finished = len(durations)
    avg = int(sum(durations) / finished) if finished else 0
    return {
        "count": finished + open_seconds,
        "finished": finished,
        "avg_seconds": avg,
        "last_seconds": durations[-1] if durations else 0,
        "by_ip": last_by_ip,
    }


def record_client_ip(
    state: dict[str, Any], username: str, addr: str, timestamp: str
) -> None:
    host, port = split_host_port(addr)
    if not host or not USERNAME_PATTERN.fullmatch(username):
        return
    bucket = state.setdefault("client_ips", {})
    if not isinstance(bucket, dict):
        bucket = {}
        state["client_ips"] = bucket
    items = bucket.get(username)
    if not isinstance(items, dict):
        items = {}
        bucket[username] = items
    item = items.get(host)
    if not isinstance(item, dict):
        item = {"port": "", "last_seen": ""}
        items[host] = item
    if port:
        item["port"] = port
    incoming = parse_history_time(timestamp)
    current = parse_history_time(str(item.get("last_seen") or ""))
    if incoming is not None:
        if current is None or incoming >= current:
            item["last_seen"] = incoming.isoformat(timespec="seconds")
    elif not str(item.get("last_seen") or "").strip():
        item["last_seen"] = timestamp


def prune_client_ips(state: dict[str, Any]) -> None:
    bucket = state.get("client_ips")
    if not isinstance(bucket, dict):
        return
    cutoff = datetime.now(timezone.utc) - timedelta(days=TRAFFIC_HISTORY_DAYS)
    for user, items in list(bucket.items()):
        if not isinstance(items, dict):
            bucket.pop(user, None)
            continue
        for ip, info in list(items.items()):
            if not isinstance(info, dict):
                items.pop(ip, None)
                continue
            seen_at = parse_history_time(str(info.get("last_seen", "")))
            if seen_at is None or seen_at < cutoff:
                items.pop(ip, None)
        ranked = sorted(
            items.items(),
            key=lambda kv: str((kv[1] or {}).get("last_seen") or ""),
            reverse=True,
        )
        bucket[user] = {name: info for name, info in ranked[:CLIENT_IP_MAX]}
        if not bucket[user]:
            bucket.pop(user, None)


def is_plausible_host(host: str) -> bool:
    text = str(host or "").strip().strip(".")
    if not text or "%" in text or " " in text or len(text) > 253:
        return False
    if is_ip_host(text):
        return True
    if not re.fullmatch(r"[A-Za-z0-9._-]+", text):
        return False
    return "." in text or text.lower() == "localhost"


def stamp_from_log_line(line: str, fallback: str = "") -> str:
    match = LOG_ISO_RE.search(str(line or ""))
    if match:
        parsed = parse_history_time(match.group(0))
        if parsed is not None:
            return parsed.isoformat(timespec="seconds")
    parsed = parse_history_time(fallback)
    if parsed is not None:
        return parsed.isoformat(timespec="seconds")
    return str(fallback or "").strip()


def apply_seen_time(item: dict[str, Any], stamp: str) -> None:
    stamp = str(stamp or "").strip()
    if not stamp:
        return
    parsed = parse_history_time(stamp)
    if parsed is not None:
        stamp = parsed.isoformat(timespec="seconds")
    if not str(item.get("first_seen") or "").strip():
        item["first_seen"] = str(item.get("last_seen") or "").strip() or stamp
    current = parse_history_time(str(item.get("last_seen") or ""))
    incoming = parse_history_time(stamp)
    if incoming is None:
        if not str(item.get("last_seen") or "").strip():
            item["last_seen"] = stamp
        return
    if current is None or incoming >= current:
        item["last_seen"] = incoming.isoformat(timespec="seconds")


def remember_log_destinations(
    state: dict[str, Any],
    log_lines: list[str],
    timestamp: str,
    users: Optional[dict[str, Any]] = None,
) -> None:
    if not isinstance(state, dict):
        return
    dest = state.setdefault("destinations", {})
    if not isinstance(dest, dict):
        dest = {}
        state["destinations"] = dest
    created: set[tuple[str, str]] = set()
    for line in log_lines or []:
        text = str(line or "")
        if "tcp error" not in text.lower():
            continue
        start = text.find("{")
        if start == -1:
            continue
        try:
            obj = json.loads(text[start:])
        except Exception:
            obj = None
        if not isinstance(obj, dict):
            continue
        user = canonical_username(str(obj.get("id", users) or "").strip())
        req = str(obj.get("reqAddr") or obj.get("req_addr") or "").strip()
        if not user or not req or not USERNAME_PATTERN.fullmatch(user):
            continue
        host, port = split_host_port(req)
        if not is_plausible_host(host):
            continue
        bucket = dest.get(user)
        if not isinstance(bucket, dict):
            bucket = {}
            dest[user] = bucket
        item = bucket.get(host)
        if not isinstance(item, dict):
            item = {
                "ip": "",
                "port": "",
                "upload": 0,
                "download": 0,
                "hits": 0,
                "first_seen": "",
                "last_seen": "",
            }
            bucket[host] = item
        if is_ip_host(host):
            item["ip"] = host
        if port:
            item["port"] = port
        line_stamp = stamp_from_log_line(text, timestamp)
        prev_last = parse_history_time(str(item.get("last_seen") or ""))
        incoming_last = parse_history_time(line_stamp)
        is_newer = prev_last is None or (incoming_last is not None and incoming_last > prev_last)
        apply_seen_time(item, line_stamp)
        key = (user, host)
        if is_newer and key not in created:
            item["hits"] = int(item.get("hits", 0) or 0) + 1
            created.add(key)
    for user, bucket in list(dest.items()):
        if not isinstance(bucket, dict):
            dest.pop(user, None)
            continue
        ranked = sorted(
            bucket.items(),
            key=lambda kv: (
                int((kv[1] or {}).get("upload", 0) or 0)
                + int((kv[1] or {}).get("download", 0) or 0)
                + int((kv[1] or {}).get("hits", 0) or 0),
                str((kv[1] or {}).get("last_seen") or ""),
            ),
            reverse=True,
        )
        dest[user] = {name: info for name, info in ranked[:DEST_MAX_PER_USER]}
        if not dest[user]:
            dest.pop(user, None)


def remember_client_ips(
    state: dict[str, Any],
    streams: list[Any],
    log_lines: list[str],
    timestamp: str,
    users: Optional[dict[str, Any]] = None,
) -> None:
    if not isinstance(state, dict):
        return
    if not isinstance(streams, list):
        streams = []
    for stream in streams:
        if not isinstance(stream, dict):
            continue
        user = canonical_username(str(stream.get("auth", users) or "").strip())
        addr = stream_client_addr(stream)
        if user and addr:
            record_client_ip(state, user, addr, timestamp)
    for line in log_lines or []:
        parsed = parse_hysteria_connect_line(str(line))
        if not parsed:
            continue
        record_client_ip(
            state,
            canonical_username(parsed[0], users),
            parsed[1],
            stamp_from_log_line(str(line), timestamp),
        )
    prune_client_ips(state)


def client_ips_for_user(
    state: Any, username: str, users: Optional[dict[str, Any]] = None
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    bucket: dict[str, Any] = {}
    if isinstance(state, dict):
        stored = state.get("client_ips")
        bucket = nested_bucket_ci(stored, username, users)
    for ip, info in bucket.items():
        if not isinstance(info, dict):
            continue
        rows.append(
            {
                "ip": str(ip),
                "port": str(info.get("port") or ""),
                "last_seen": str(info.get("last_seen") or ""),
            }
        )
    rows.sort(key=lambda item: item["last_seen"], reverse=True)
    return rows[:CLIENT_IP_MAX]


def normalize_isp(raw: Any) -> str:
    text = str(raw or "").strip()
    for name in GEO_ISP_NAMES:
        if name in text:
            return name
    lowered = text.lower()
    if any(k in lowered for k in ("china telecom", "chinatelecom")):
        return "电信"
    if "chinanet" in lowered and "unicom" not in lowered:
        return "电信"
    if any(k in lowered for k in ("china mobile", "chinamobile", "cmcc")):
        return "移动"
    if any(k in lowered for k in ("china unicom", "chinaunicom", "unicom", "cnc group", "china169")):
        return "联通"
    if "broadcast" in lowered or "cbn" in lowered:
        return "广电"
    return ""


PROVINCE_EN_TO_ZH = {
    "beijing": "北京", "tianjin": "天津", "shanghai": "上海", "chongqing": "重庆",
    "hebei": "河北", "shanxi": "山西", "shaanxi sheng": "陕西", "shaanxi": "陕西",
    "liaoning": "辽宁", "jilin": "吉林", "heilongjiang": "黑龙江", "jiangsu": "江苏",
    "zhejiang": "浙江", "anhui": "安徽", "fujian": "福建", "jiangxi": "江西",
    "shandong": "山东", "henan": "河南", "hubei": "湖北", "hunan": "湖南",
    "guangdong": "广东", "hainan": "海南", "sichuan": "四川", "guizhou": "贵州",
    "yunnan": "云南", "shannxi": "陕西", "gansu": "甘肃", "qinghai": "青海",
    "taiwan": "台湾", "guangxi": "广西", "neimenggu": "内蒙古", "inner mongolia": "内蒙古",
    "xizang": "西藏", "tibet": "西藏", "ningxia": "宁夏", "xinjiang": "新疆",
}
CITY_EN_TO_ZH = {
    "xian": "西安", "xian city": "西安", "xianyang": "咸阳", "yulin": "榆林",
    "guangzhou": "广州", "dongguan": "东莞", "shenzhen": "深圳", "foshan": "佛山",
    "dongguang": "东莞", "guangzhou shi": "广州",
}


def _translate_en_region(region: str, city: str) -> tuple[str, str]:
    p_key = re.sub(r"\s+sheng$", "", region.lower().strip())
    prov_zh = PROVINCE_EN_TO_ZH.get(region.lower().strip()) or PROVINCE_EN_TO_ZH.get(p_key, region)
    if city:
        c_norm = re.sub(r"[^a-z ]", "", city.lower()).strip()
        city_zh = CITY_EN_TO_ZH.get(c_norm)
        if city_zh:
            city = city_zh
    if prov_zh and prov_zh != region:
        region = prov_zh
    return region, city


def _clean_region(text: Any) -> str:
    value = str(text or "").strip()
    for suffix in ("特别行政区", "维吾尔自治区", "回族自治区", "壮族自治区", "自治区", "省", "市"):
        if value.endswith(suffix) and len(value) > len(suffix):
            value = value[: -len(suffix)]
            break
    return value


def _format_geo_result(cc: str, region: Any, city: Any, isp: Any, country_name: str = "") -> dict[str, str]:
    cc = str(cc or "").strip().upper()
    isp_text = normalize_isp(isp)
    prov = _clean_region(region)
    city_text = _clean_region(city)
    if city_text and city_text != prov:
        loc = f"{prov} {city_text}".strip()
    else:
        loc = prov or city_text
    country = COUNTRY_ZH_BY_CC.get(cc) or str(country_name or "").strip()
    return {"cc": cc, "loc": loc, "isp": isp_text, "country": country}


def _http_get_text(url: str, encoding: str = "utf-8", timeout: float = 4.0) -> str:
    req = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0", "accept": "application/json,text/plain,*/*"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode(encoding, "replace")


def _http_post_json(url: str, payload: Any, timeout: float = 5.0) -> list[Any]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json", "User-Agent": "hy2-aio"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8", "replace"))
    if not isinstance(data, list):
        raise ValueError("batch response not list")
    return data


def fetch_ip_geo_batch(ips: list[str]) -> dict[str, Optional[dict[str, str]]]:
    """一次批量请求查多个公网 IP（海外 VPS 约 0.2s），未命中的由调用方并发兜底。"""
    targets = []
    for ip in ips:
        try:
            if ipaddress.ip_address(str(ip)).is_global:
                targets.append(str(ip))
        except ValueError:
            continue
    found: dict[str, Optional[dict[str, str]]] = {}
    for start in range(0, len(targets), 100):
        chunk = targets[start:start + 100]
        try:
            rows = _http_post_json(GEO_BATCH_URL, [{"query": ip} for ip in chunk], timeout=5.0)
        except Exception:
            break
        for row in rows:
            if not isinstance(row, dict):
                continue
            ip = str(row.get("query") or "").strip()
            if row.get("status") != "success" or not ip:
                continue
            g = _format_geo_result(
                str(row.get("countryCode") or ""),
                row.get("regionName"),
                row.get("city"),
                row.get("isp"),
                str(row.get("country") or ""),
            )
            if g["cc"] == "CN" and not g["loc"]:
                g["loc"] = "中国"
            found[ip] = g
    return found


def _fetch_geo_china(ip: str) -> dict[str, str]:
    text = _http_get_text(
        f"https://whois.pconline.com.cn/ipJson.jsp?ip={urllib.parse.quote(ip)}&json=true",
        encoding="gb18030",
    )
    data = json.loads(text.strip())
    if not isinstance(data, dict) or data.get("err") or not data.get("pro"):
        raise ValueError("pconline empty")
    addr = str(data.get("addr") or "")
    isp_raw = data.get("isp")
    if not isp_raw and any(name in addr for name in GEO_ISP_NAMES):
        isp_raw = addr
    return _format_geo_result("CN", data.get("pro"), data.get("city"), isp_raw)


def _fetch_geo_global(ip: str) -> dict[str, str]:
    data = json.loads(_http_get_text(f"https://ipwho.is/{urllib.parse.quote(ip)}"))
    if not isinstance(data, dict) or data.get("success") is False or not data.get("country_code"):
        raise ValueError("ipwho.is failed")
    conn = data.get("connection") if isinstance(data.get("connection"), dict) else {}
    isp = conn.get("isp") or conn.get("org") or ""
    region_raw, city_raw = data.get("region"), data.get("city")
    cc_raw = str(data.get("country_code") or "").upper()
    if cc_raw == "CN":
        region_raw, city_raw = _translate_en_region(str(region_raw or ""), str(city_raw or ""))
    result = _format_geo_result(
        cc_raw, region_raw, city_raw, isp,
        str(data.get("country") or ""),
    )
    if result["cc"] == "CN" and not result["isp"]:
        # 国外库运营商识别弱时，再补一次国内源拿运营商（3s 超时，拖慢也不影响主结果）
        try:
            domestic = _fetch_geo_china_with_timeout(ip, 3.0)
            result["isp"] = domestic.get("isp") or ""
        except Exception:
            pass
    return result


def _fetch_geo_china_with_timeout(ip: str, timeout: float) -> dict[str, str]:
    text = _http_get_text(
        f"https://whois.pconline.com.cn/ipJson.jsp?ip={urllib.parse.quote(ip)}&json=true",
        encoding="gb18030",
        timeout=timeout,
    )
    data = json.loads(text.strip())
    if not isinstance(data, dict) or data.get("err") or not data.get("pro"):
        raise ValueError("pconline empty")
    addr = str(data.get("addr") or "")
    isp_raw = data.get("isp")
    if not isp_raw and any(name in addr for name in GEO_ISP_NAMES):
        isp_raw = addr
    return _format_geo_result("CN", data.get("pro"), data.get("city"), isp_raw)


def fetch_ip_geo(ip: str) -> Optional[dict[str, str]]:
    try:
        addr = ipaddress.ip_address(str(ip or "").strip())
    except ValueError:
        return None
    if not addr.is_global:
        return None
    try:
        result = _fetch_geo_global(str(addr))
    except Exception:
        return None
    if result["cc"] == "CN" and not result["loc"]:
        result["loc"] = "中国"
    return result


def _load_geo_cache(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {}
        if data.get("v") != GEO_CACHE_VERSION or not isinstance(data.get("items"), dict):
            # 版本不一致直接视为空缓存（旧 miss / 英文地名不沿用）
            return {}
        return data["items"]
    except Exception:
        return {}


def _lookup_cached_geo(path: Path, ip: str) -> Optional[dict[str, Any]]:
    now = time.time()
    with _GEO_LOCK:
        entry = _load_geo_cache(path).get(ip)
        if not isinstance(entry, dict):
            return None
        ts = float(entry.get("ts") or 0)
        data = entry.get("data")
        if isinstance(data, dict) and now - ts < GEO_SUCCESS_TTL:
            return dict(data)
        if entry.get("miss") and now - ts < GEO_FAILURE_TTL:
            return _GEO_MISS
        return None


def _store_geo_result(path: Path, ip: str, data: Optional[dict[str, str]]) -> None:
    with _GEO_LOCK:
        cache = _load_geo_cache(path)
        now = time.time()
        if data:
            cache[ip] = {"ts": now, "data": data}
        else:
            cache[ip] = {"ts": now, "miss": True}
        # 清掉过期太久的条目，防止文件无限增长
        cache = {
            k: v for k, v in cache.items()
            if isinstance(v, dict) and now - float(v.get("ts") or 0) < GEO_SUCCESS_TTL * 2
        }
        try:
            atomic_json(path, {"v": GEO_CACHE_VERSION, "items": cache})
        except Exception:
            pass


def attach_ip_geos(
    client_ips: list[dict[str, Any]],
    egress_ip: str = "",
    cache_file: Optional[Path] = None,
    async_lookup: bool = True,
) -> dict[str, Any]:
    """给客户端和出口 IP 附上归属地 geo；未缓存的公网 IP 后台异步补查，不阻塞面板响应。"""
    path = cache_file or GEO_CACHE_FILE
    targets: list[str] = []
    def _is_public(text: str) -> bool:
        try:
            return ipaddress.ip_address(text).is_global
        except ValueError:
            return False

    for item in client_ips:
        ip = str(item.get("ip") or "").strip()
        if not ip or not _is_public(ip):
            continue
        cached = _lookup_cached_geo(path, ip)
        if cached is _GEO_MISS:
            continue
        if cached:
            item["geo"] = cached
        else:
            targets.append(ip)

    egress_geo: Optional[dict[str, str]] = None
    egress_cached = False
    egress = str(egress_ip or "").strip()
    if egress and not _is_public(egress):
        egress = ""
    if egress:
        cached_eg = _lookup_cached_geo(path, egress)
        if cached_eg is _GEO_MISS:
            egress_cached = True
        elif cached_eg:
            egress_geo = cached_eg
            egress_cached = True

    todo = list(dict.fromkeys(targets + ([egress] if egress and not egress_cached else [])))
    if not todo:
        return {"egress_geo": egress_geo}

    def _worker(ips: list[str]) -> None:
        try:
            # 主路径：批量接口一次拿完（约 0.2s）
            found = fetch_ip_geo_batch(ips)
            missing = [one for one in ips if not found.get(one)]
            # 兜底：少量未命中的 IP 并发查 ipwho.is，不串行干等
            if missing:
                from concurrent.futures import ThreadPoolExecutor

                def _safe_fetch(ip: str) -> Optional[dict[str, str]]:
                    try:
                        return fetch_ip_geo(ip)
                    except Exception:
                        return None

                with ThreadPoolExecutor(max_workers=min(8, len(missing))) as pool:
                    for one, data in zip(missing, pool.map(_safe_fetch, missing)):
                        found[one] = data
            for one in ips:
                _store_geo_result(path, one, found.get(one))
        finally:
            with _GEO_LOCK:
                _GEO_PENDING.difference_update(ips)

    if not async_lookup:
        _worker(todo)
        for item in client_ips:
            cached = _lookup_cached_geo(path, item.get("ip", ""))
            if cached and cached is not _GEO_MISS:
                item["geo"] = cached
        sync_egress = _lookup_cached_geo(path, egress) if egress else None
        # 缓存 miss 的内部哨兵法不能外泄（否则 JSON 序列化直接炸）
        if not isinstance(sync_egress, dict):
            sync_egress = None
        return {"egress_geo": sync_egress}

    with _GEO_LOCK:
        fresh = [one for one in todo if one not in _GEO_PENDING]
        _GEO_PENDING.update(fresh)
    if fresh:
        threading.Thread(target=_worker, args=(fresh,), daemon=True).start()
    return {"egress_geo": egress_geo}


def hysteria_connect_log_lines() -> list[str]:
    try:
        result = subprocess.run(
            [
                "journalctl",
                "-u",
                "hysteria-server.service",
                "--since",
                "15 min ago",
                "-n",
                "800",
                "-o",
                "cat",
                "--no-pager",
            ],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
    except Exception:
        return []
    return result.stdout.splitlines() if result.stdout else []


def stream_target(stream: dict[str, Any]) -> dict[str, str]:
    hooked_host, hooked_port = split_host_port(str(stream.get("hooked_req_addr") or ""))
    req_host, req_port = split_host_port(str(stream.get("req_addr") or ""))
    port = hooked_port or req_port
    ip = ""
    if is_ip_host(req_host):
        ip = req_host
    elif is_ip_host(hooked_host):
        ip = hooked_host
    host = ""
    if hooked_host and not is_ip_host(hooked_host):
        host = hooked_host
    elif req_host and not is_ip_host(req_host):
        host = req_host
    else:
        host = ip or hooked_host or req_host
    return {"host": host, "ip": ip, "port": port}


def normalize_streams_payload(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, dict):
        raw = payload.get("streams", [])
        return [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    return []


def remember_user_streams(
    state: dict[str, Any],
    streams: list[Any],
    timestamp: str,
    users: Optional[dict[str, Any]] = None,
) -> None:
    seen = state.setdefault("stream_bytes", {})
    dest = state.setdefault("destinations", {})
    if not isinstance(seen, dict):
        seen = {}
        state["stream_bytes"] = seen
    if not isinstance(dest, dict):
        dest = {}
        state["destinations"] = dest
    current: set[str] = set()
    if not isinstance(streams, list):
        streams = []
    for stream in streams:
        if not isinstance(stream, dict):
            continue
        user = canonical_username(str(stream.get("auth", users) or "").strip())
        if not user:
            continue
        key = f"{user}:{stream.get('connection')}:{stream.get('stream')}"
        current.add(key)
        try:
            tx = int(stream.get("tx") or 0)
            rx = int(stream.get("rx") or 0)
        except (TypeError, ValueError):
            tx = rx = 0
        prev = seen.get(key)
        first = not isinstance(prev, dict)
        prev_tx = int((prev or {}).get("tx", 0) or 0) if isinstance(prev, dict) else 0
        prev_rx = int((prev or {}).get("rx", 0) or 0) if isinstance(prev, dict) else 0
        dtx = counter_delta(tx, prev_tx)
        drx = counter_delta(rx, prev_rx)
        seen[key] = {"tx": tx, "rx": rx}
        target = stream_target(stream)
        host = target["host"] or target["ip"] or "unknown"
        bucket = dest.setdefault(user, {})
        if not isinstance(bucket, dict):
            bucket = {}
            dest[user] = bucket
        item = bucket.get(host)
        if not isinstance(item, dict):
            item = {
                "ip": "",
                "port": "",
                "upload": 0,
                "download": 0,
                "hits": 0,
                "first_seen": "",
                "last_seen": "",
            }
            bucket[host] = item
        if target["ip"]:
            item["ip"] = target["ip"]
        if target["port"]:
            item["port"] = target["port"]
        item["upload"] = int(item.get("upload", 0) or 0) + dtx
        item["download"] = int(item.get("download", 0) or 0) + drx
        if first:
            item["hits"] = int(item.get("hits", 0) or 0) + 1
        apply_seen_time(
            item,
            str(stream.get("last_active_at") or stream.get("started_at") or timestamp),
        )
    for stale in [key for key in list(seen) if key not in current]:
        seen.pop(stale, None)
    cutoff = datetime.now(timezone.utc) - timedelta(days=TRAFFIC_HISTORY_DAYS)
    for user, bucket in list(dest.items()):
        if not isinstance(bucket, dict):
            dest.pop(user, None)
            continue
        for host, item in list(bucket.items()):
            if not isinstance(item, dict):
                bucket.pop(host, None)
                continue
            seen_at = parse_history_time(str(item.get("last_seen", "")))
            if seen_at is None or seen_at < cutoff:
                bucket.pop(host, None)
        ranked = sorted(
            bucket.items(),
            key=lambda kv: int((kv[1] or {}).get("upload", 0) or 0)
            + int((kv[1] or {}).get("download", 0) or 0),
            reverse=True,
        )
        dest[user] = {name: info for name, info in ranked[:DEST_MAX_PER_USER]}
        if not dest[user]:
            dest.pop(user, None)


def live_streams_from_payload(
    payload: Any, username: str, users: Optional[dict[str, Any]] = None
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for stream in normalize_streams_payload(payload):
        if canonical_username(str(stream.get("auth", users) or "").strip(), users) != username:
            continue
        target = stream_target(stream)
        client_raw = stream_client_addr(stream)
        client_host, client_port = split_host_port(client_raw)
        try:
            upload = int(stream.get("tx") or 0)
            download = int(stream.get("rx") or 0)
        except (TypeError, ValueError):
            upload = download = 0
        rows.append(
            {
                "host": target["host"] or target["ip"] or "unknown",
                "ip": target["ip"],
                "port": target["port"],
                "client": client_host,
                "client_port": client_port,
                "upload": upload,
                "download": download,
                "state": str(stream.get("state") or ""),
                "last_active": str(stream.get("last_active_at") or ""),
            }
        )
    rows.sort(key=lambda row: row["upload"] + row["download"], reverse=True)
    return rows[:DEST_MAX_PER_USER]


def sites_from_state(
    state: Any, username: str, users: Optional[dict[str, Any]] = None
) -> list[dict[str, Any]]:
    bucket: dict[str, Any] = {}
    if isinstance(state, dict):
        dest = state.get("destinations")
        bucket = nested_bucket_ci(dest, username, users)
    cutoff = datetime.now(timezone.utc) - timedelta(days=TRAFFIC_HISTORY_DAYS)
    rows: list[dict[str, Any]] = []
    for host, item in bucket.items():
        if not isinstance(item, dict):
            continue
        seen_at = parse_history_time(str(item.get("last_seen", "")))
        if seen_at is not None and seen_at < cutoff:
            continue
        upload = int(item.get("upload", 0) or 0)
        download = int(item.get("download", 0) or 0)
        rows.append(
            {
                "host": str(host),
                "root": root_host(str(host)),
                "ip": str(item.get("ip") or ""),
                "port": str(item.get("port") or ""),
                "upload": upload,
                "download": download,
                "total": upload + download,
                "hits": int(item.get("hits", 0) or 0),
                "first_seen": str(item.get("first_seen") or item.get("last_seen") or ""),
                "last_seen": str(item.get("last_seen") or ""),
            }
        )
    rows.sort(key=lambda row: (row["total"], row["hits"]), reverse=True)
    return rows[:DEST_MAX_PER_USER]


def parse_history_time(raw: str) -> Optional[datetime]:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc)


def history_files(history_csv: Path) -> list[Path]:
    files: list[Path] = []
    rotated = history_csv.with_name("history.csv.1")
    if rotated.exists():
        files.append(rotated)
    if history_csv.exists():
        files.append(history_csv)
    return files


def load_user_history_rows(
    history_csv: Path, username: str
) -> list[tuple[datetime, int, int]]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=TRAFFIC_HISTORY_DAYS)
    rows: list[tuple[datetime, int, int]] = []
    for path in history_files(history_csv):
        try:
            with path.open(newline="", encoding="utf-8") as file:
                reader = csv.DictReader(file)
                for item in reader:
                    if str(item.get("用户", "")).strip() != username:
                        continue
                    stamp = parse_history_time(str(item.get("时间", "")))
                    if stamp is None or stamp < cutoff:
                        continue
                    try:
                        upload = int(item.get("用户上传", 0) or 0)
                        download = int(item.get("用户下载", 0) or 0)
                    except (TypeError, ValueError):
                        continue
                    rows.append((stamp, max(upload, 0), max(download, 0)))
        except OSError:
            continue
    rows.sort(key=lambda item: item[0])
    return rows


def series_from_history(rows: list[tuple[datetime, int, int]]) -> list[dict[str, Any]]:
    series: list[dict[str, Any]] = []
    prev_up: Optional[int] = None
    prev_down: Optional[int] = None
    for stamp, upload, download in rows:
        if prev_up is None or prev_down is None:
            prev_up, prev_down = upload, download
            continue
        up = counter_delta(upload, prev_up)
        down = counter_delta(download, prev_down)
        prev_up, prev_down = upload, download
        series.append(
            {
                "t": stamp.isoformat(timespec="seconds"),
                "up": up,
                "down": down,
            }
        )
    return series
