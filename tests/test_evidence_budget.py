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


def _all_whole_sections(desc):
    """Independent finite oracle used only for small synthetic descriptors."""
    full = desc.to_text()
    sections = [r.to_lines() for r in desc.results]
    footer = full.splitlines()[-1]
    suffix = "\n".join([line for sec in sections for line in [*sec, ""]] + [footer])
    assert full.endswith(suffix)
    prefix = full[:-len(suffix)]
    order = sorted(range(len(sections)), key=lambda i: {"codes": 0, "ocr": 1, "tables": 2}.get(desc.results[i].name, 3))
    candidates = {}
    for mask in range(1 << len(sections)):
        include = {i for i in range(len(sections)) if mask & (1 << i)}
        omitted = [f"{r.name} ({'available' if r.available else 'unavailable'})"
                   for i, r in enumerate(desc.results) if i not in include]
        lines = []
        if omitted:
            lines += ["omitted complete sections (budget): " + ", ".join(omitted),
                      "Omitted evidence is unknown here; request the module or full output.", ""]
        for i, sec in enumerate(sections):
            if i in include:
                lines += [*sec, ""]
        candidates[mask] = (tuple(i in include for i in order), prefix + "\n".join([*lines, footer]))
    return candidates


def test_budget_can_require_multiple_length_saving_sections():
    desc = ImageDescriptor("fixture", 10, 10, [
        ModuleResult("codes", "Codes", True, render=lambda _: ["payload " * 100]),
        ModuleResult("long_optional_section_one", "A", True, render=lambda _: ["none"]),
        ModuleResult("long_optional_section_two", "B", True, render=lambda _: ["none"]),
    ])
    candidates = _all_whole_sections(desc)
    expected = candidates[6][1]  # Both short sections; the long codes section remains omitted.
    budget = len(expected)
    assert len(candidates[0][1]) > budget
    assert len(candidates[2][1]) > budget and len(candidates[4][1]) > budget
    assert desc.to_text(max_chars=budget) == expected
    with pytest.raises(ValueError, match="too small"):
        desc.to_text(max_chars=budget-1)


def test_budget_preserves_higher_priority_using_later_saving_sections():
    desc = ImageDescriptor("fixture", 10, 10, [
        ModuleResult("ocr", "OCR", True, render=lambda _: ["large " * 150]),
        ModuleResult("codes", "Codes", True, render=lambda _: ["literal 000123 " * 5]),
        ModuleResult("long_optional_section_one", "A", True, render=lambda _: ["none"]),
        ModuleResult("long_optional_section_two", "B", True, render=lambda _: ["none"]),
    ])
    candidates = _all_whole_sections(desc)
    expected = candidates[14][1]
    budget = len(expected)
    assert len(candidates[2][1]) > budget
    assert len(expected) < len(desc.to_text())
    assert desc.to_text(max_chars=budget) == expected
    assert "literal 000123" in expected and "ocr (available)" in expected


def test_budget_matches_exhaustive_priority_oracle_across_seeded_sections():
    import random
    rng = random.Random(998382)
    for _ in range(90):
        count = rng.randrange(0, 8)
        names = ["codes", "ocr", "tables"] + ["option_" + "x"*k for k in range(1, 8)]
        rng.shuffle(names)
        results = []
        for name in names[:count]:
            available = rng.choice([True, True, False])
            body = ["é色" * rng.randrange(0, 25), "literal " * rng.randrange(0, 12)][:rng.randrange(0, 3)]
            results.append(ModuleResult(name, name[:rng.randrange(1, 10)], available,
                           note="missing " + "x"*rng.randrange(0, 15), render=lambda _, body=body: body))
        desc = ImageDescriptor("neutral-色", 11, 19, results)
        candidates = list(_all_whole_sections(desc).values())
        # Test every subset boundary and both adjacent character budgets.
        budgets = {1, len(desc.to_text())}
        for _, text in candidates:
            budgets.update((max(1, len(text)-1), len(text), len(text)+1))
        for budget in sorted(budgets):
            feasible = [(score, text) for score, text in candidates if len(text) <= budget]
            if not feasible:
                with pytest.raises(ValueError, match="too small"):
                    desc.to_text(max_chars=budget)
            else:
                expected = max(feasible)[1]
                actual = desc.to_text(max_chars=budget)
                assert actual == expected and len(actual) <= budget
