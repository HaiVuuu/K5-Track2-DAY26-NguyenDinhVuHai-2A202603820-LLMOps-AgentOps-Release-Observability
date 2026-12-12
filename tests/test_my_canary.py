"""Tests riêng cho Bonus B1: StickyRouter (canary giữ nguyên bundle theo session)."""

from lab.canary import StickyRouter


def test_sticky_assignment_persists_across_percent_increase():
    """Session đã gán cohort không bị đổi bundle giữa chừng khi tăng tỉ lệ canary (5% -> 50% -> 100%)."""
    router = StickyRouter(salt="logix")
    router.set_percent(5)

    # Tìm một session ban đầu rơi vào "stable" (bucket >= 5)
    stable_sid = next(f"sess-{i}" for i in range(1000) if router.bucket(f"sess-{i}") >= 5)
    assert router.assign(stable_sid) == "stable"

    # Tăng tỉ lệ canary lên 100%: session đang mở vẫn phải giữ "stable"
    router.set_percent(100)
    assert router.assign(stable_sid) == "stable"

    # Tìm một session ban đầu rơi vào "canary" (bucket < 5)
    router.set_percent(5)
    canary_sid = next(f"sess-{i}" for i in range(1000) if router.bucket(f"sess-{i}") < 5)
    assert router.assign(canary_sid) == "canary"

    # Giảm tỉ lệ canary xuống 0%: session đang mở vẫn phải giữ "canary"
    router.set_percent(0)
    assert router.assign(canary_sid) == "canary"


def test_abort_keeps_existing_canary_and_routes_new_to_stable():
    """Khi abort: canary_percent về 0, session mới đi stable, session canary cũ giữ nguyên và được trả về sorted."""
    router = StickyRouter(salt="logix")
    router.set_percent(50)

    sids = [f"ticket-{i}" for i in range(20)]
    expected_canary = sorted(sid for sid in sids if router.assign(sid) == "canary")
    assert len(expected_canary) > 0

    drained = router.abort()
    assert drained == expected_canary
    assert router.aborted is True
    assert router.canary_percent == 0

    # Session canary cũ vẫn giữ "canary" để drain có kiểm soát
    for sid in expected_canary:
        assert router.assign(sid) == "canary"

    # Session mới hoàn toàn phải đi "stable" dù bucket < 50
    new_sid = next(f"new-{i}" for i in range(1000) if router.bucket(f"new-{i}") < 50)
    assert router.assign(new_sid) == "stable"
