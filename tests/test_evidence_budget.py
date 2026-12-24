import pytest

from blindsight.descriptor import ImageDescriptor, ModuleResult


def test_budget_preserves_exact_whole_sections_and_reports_unavailable():
    def evidence(name, line, available=True):
        return ModuleResult(name, name.upper(), available, note="not installed",
                            render=lambda _: [line])
    desc = ImageDescriptor("synthetic", 301, 203, [
        evidence("regions", "region description " * 200),
        evidence("codes", "payload: 000000125.09"),
        evidence("ocr", "uncertain numeric conflict 001.20 vs 001.70"),
        evidence("tables", "", False)])
    full = desc.to_text()
    compact = desc.to_text(max_chars=420)
    assert len(compact) <= 420
    assert "payload: 000000125.09" in compact
    assert "uncertain numeric conflict 001.20 vs 001.70" in compact
    assert "regions (available)" in compact
    assert "unknown here" in compact
    assert "not installed" in compact or "tables (unavailable)" in compact
    assert "region description" not in compact
    assert desc.to_text(max_chars=len(full)) == full
    assert desc.to_json()["modules"]["regions"]["available"]
    with pytest.raises(ValueError, match="too small"):
        desc.to_text(max_chars=20)


@pytest.mark.parametrize("value", [-1, False, 1.5, "120"])
def test_budget_rejects_non_positive_integer(value):
    with pytest.raises(ValueError, match="positive integer"):
        ImageDescriptor("sample", 1, 1).to_text(max_chars=value)
