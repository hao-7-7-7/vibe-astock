"""腾讯行情失败降级新浪备源(2026-12-22 盯盘补丁)。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sources import tencent  # noqa: E402
from sources.mappers_cn import tencent_quotes_map  # noqa: E402

SINA_LINE = ('var hq_str_sz002583="海能达,12.410,11.280,11.470,12.410,11.300,11.460,11.470,'
             '301157082,3634796676.650,100,11.460,6800,11.450,14100,11.440,6600,11.430,47300,11.420,'
             '28700,11.470,66300,11.490,17200,11.500,61600,11.510,147000,11.520,2026-12-22,10:33:39,00";')


class _Resp:
    text = SINA_LINE

    def raise_for_status(self):
        pass


def test_sina_fallback_when_tencent_fails(monkeypatch):
    monkeypatch.setattr(tencent, "_tencent_quotes_raw", lambda codes: (_ for _ in ()).throw(TimeoutError("qt.gtimg.cn timeout")))
    monkeypatch.setattr(tencent, "http_get", lambda *a, **k: _Resp())
    r = tencent.tencent_quotes(["002583"])
    q = r["002583"]
    assert q["_source"] == "sina"
    assert q["price"] == 11.47 and q["last_close"] == 11.28 and q["open"] == 12.41
    assert q["limit_up"] == 12.41 and q["quote_time"] == "20261222103339"
    assert q["amount_wan"] == 3634796676.650 / 1e4
    assert q["pe_ttm"] is None  # 备源没有的字段不编造


def test_no_fallback_for_hk_us(monkeypatch):
    monkeypatch.setattr(tencent, "_tencent_quotes_raw", lambda codes: (_ for _ in ()).throw(TimeoutError("timeout")))
    try:
        tencent.tencent_quotes(["hkHSI"])
    except TimeoutError:
        pass
    else:
        raise AssertionError("港股无备源时应抛原错,不冒充")


def test_mapper_marks_sina_partial():
    result = {"002583": {"name": "海能达", "query": "sz002583", "price": 11.47, "change_pct": 1.68,
                         "quote_time": "20261222103339", "_source": "sina", "_limit_computed": True}}
    ctx = {"script": "tx_quotes_batch", "symbol": "MARKET", "market": "CN", "source": "tencent",
           "endpoint": "qt.gtimg.cn/q 批量", "args": {}}
    mapped = tencent_quotes_map(result, ctx)
    assert mapped["status"] == "partial"
    assert mapped["extra"]["used_sources"] == ["sina"]
    assert "备源" in mapped["degraded"]
    assert all(e["source"] == "sina" for e in mapped["evidence"])
