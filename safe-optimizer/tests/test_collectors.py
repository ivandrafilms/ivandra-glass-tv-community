from ivandra_optimizer import demo
from ivandra_optimizer.collectors import (
    collect_animations,
    collect_inventory,
    parse_df,
    parse_meminfo,
    parse_pm_list,
    parse_scale,
)


def test_pm_list_with_and_without_paths():
    out = parse_pm_list("package:/data/app/a-1/base.apk=com.a\npackage:com.b\nbasura\n")
    assert out == {"com.a": "/data/app/a-1/base.apk", "com.b": ""}


def test_pm_list_path_containing_equals():
    out = parse_pm_list("package:/data/app/x=y/base.apk=com.z\n")
    assert out == {"com.z": "/data/app/x=y/base.apk"}


def test_inventory_flags_and_protection():
    r = demo.demo_runner()
    pk = {p.name: p for p in collect_inventory(r, demo.AFTMM_SERIAL)}
    assert pk["com.amazon.tv.launcher"].system and pk["com.amazon.tv.launcher"].protected
    assert pk["com.amazon.tv.csapp"].disabled
    assert not pk["com.spotify.tv.android"].system
    assert not pk["com.spotify.tv.android"].protected
    for name in ("com.netflix.ninja", "com.amazon.firebat", "com.amazon.firetv.youtube",
                 "com.amazon.bueller.photos", "com.amazon.device.software.ota", "com.android.bluetooth"):
        assert pk[name].protected, name


def test_meminfo():
    m = parse_meminfo(demo.MEMINFO)
    assert m.total_kb == 1771356 and m.available_kb == 498212
    assert 70 < m.used_pct < 73


def test_meminfo_without_memavailable():
    m = parse_meminfo("MemTotal: 1000 kB\nMemFree: 100 kB\nBuffers: 50 kB\nCached: 250 kB\n")
    assert m.available_kb == 400
    assert m.used_pct == 60.0


def test_df_toybox():
    ms = {m.mountpoint: m for m in parse_df(demo.DF_TOYBOX)}
    assert ms["/data"].size_kb == 5160576
    assert ms["/system"].used_pct == 97.2


def test_df_toolbox_suffixes():
    ms = {m.mountpoint: m for m in parse_df(demo.DF_TOOLBOX)}
    assert ms["/data"].size_kb == int(round(4.9 * 1024 * 1024))
    assert ms["/cache"].avail_kb == int(round(246.9 * 1024))


def test_df_empty_and_garbage():
    assert parse_df("") == []
    assert parse_df("Filesystem 1K-blocks Used Available Use% Mounted on\nbasura\n") == []


def test_animation_scales():
    assert parse_scale("null") is None
    assert parse_scale("0.5\n") == 0.5
    assert parse_scale("abc") is None
    a = collect_animations(demo.demo_runner(), demo.AFTMM_SERIAL)
    assert a == {"window_animation_scale": 1.0, "transition_animation_scale": 1.0,
                 "animator_duration_scale": None}
