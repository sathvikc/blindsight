"""Score one or more blind packet responses. Only the administrator uses the key."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from prepare import HERE


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError(f"duplicate JSON key {name!r}")
        result[name] = value
    return result


def read_answers(path: Path, expected: dict) -> dict:
    answers = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    if not isinstance(answers, dict) or answers.keys() != expected.keys():
        raise ValueError(f"{path}: expected exactly the keys {', '.join(expected)}")
    if any(value not in ("A", "B", "C", "D") for value in answers.values()):
        raise ValueError(f"{path}: each response must be an uppercase letter A-D")
    return answers


def tally(rows: list[tuple]) -> dict:
    total = len(rows)
    correct = sum(hit for _, _, _, hit in rows)
    return {"correct": correct, "total": total, "accuracy": round(correct / total, 4),
            "expected_correct_uniform_guessing": total / 4}


def score(key: dict, responses: dict) -> dict:
    rows = []
    outcomes = defaultdict(dict)
    for packet, answers in responses.items():
        for item, letter in answers.items():
            record = key[packet][item]
            hit = letter == record["correct"]
            rows.append((packet, record["arm"], record["stratum"], hit))
            if record["stratum"] != "control":
                outcomes[record["case"]][record["arm"]] = hit
    primary = [row for row in rows if row[2] != "control"]
    controls = [row for row in rows if row[2] == "control"]

    def grouped(observations: list[tuple], column: int) -> dict:
        groups = defaultdict(list)
        for row in observations:
            groups[row[column]].append(row)
        return {name: tally(group) for name, group in sorted(groups.items())}

    stats = {"primary": tally(primary), "by_arm": grouped(primary, 1),
             "by_stratum": grouped(primary, 2), "by_packet": grouped(primary, 0),
             "controls": tally(controls), "controls_by_arm": grouped(controls, 1)}
    for baseline in ("json", "palette"):
        paired = Counter((observed[baseline], observed["json_palette"])
                         for observed in outcomes.values() if {baseline, "json_palette"} <= observed.keys())
        stats[f"json_palette_vs_{baseline}_same_cases"] = {
            "pairs": sum(paired.values()),
            "combined_only_correct": paired[False, True],
            "baseline_only_correct": paired[True, False],
            "both_correct": paired[True, True],
            "both_incorrect": paired[False, False],
        }
    stats["incorrect_items_by_packet"] = {
        packet: sorted((item for item, answer in received.items()
                        if answer != key[packet][item]["correct"]), key=int)
        for packet, received in responses.items()
    }
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--key", type=Path, default=HERE / "answer-key.json")
    parser.add_argument("responses", type=Path, nargs="+",
                        help="packet-1.json through packet-4.json, one response per selected packet")
    args = parser.parse_args()
    key = json.loads(args.key.read_text(encoding="utf-8"))
    duplicates = [name for name, count in Counter(p.stem for p in args.responses).items() if count > 1]
    if duplicates:
        parser.error(f"repeated packet response: {', '.join(duplicates)}")
    try:
        responses = {path.stem: read_answers(path, key[path.stem]) for path in args.responses}
    except (KeyError, OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(score(key, responses), indent=2))


if __name__ == "__main__":
    main()
