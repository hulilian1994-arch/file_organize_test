import argparse
import datetime as _dt
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Rule:
    category: str
    keywords: tuple[str, ...]


DEFAULT_RULES: list[Rule] = [
    Rule("财务", ("发票", "报销", "账单", "对账", "费用")),
    Rule("合同", ("合同", "协议")),
    Rule("项目", ("项目", "PRD", "需求", "方案", "设计")),
    Rule("会议", ("会议", "纪要")),
    Rule("图片", ("截图", "照片")),
]


def _pick_category(name: str, rules: list[Rule], default_category: str) -> str:
    for rule in rules:
        for kw in rule.keywords:
            if kw and kw in name:
                return rule.category
    return default_category


_SUFFIX_RE = re.compile(r"^(?P<stem>.*?)(?: \((?P<n>\d+)\))?$")


def _unique_target_path(target: Path) -> Path:
    if not target.exists():
        return target

    m = _SUFFIX_RE.match(target.stem)
    stem = m.group("stem") if m else target.stem
    start_n = int(m.group("n")) if (m and m.group("n")) else 0

    parent = target.parent
    suffix = target.suffix
    n = max(start_n, 0) + 1
    while True:
        candidate = parent / f"{stem} ({n}){suffix}"
        if not candidate.exists():
            return candidate
        n += 1


def _move(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst = _unique_target_path(dst)
    shutil.move(str(src), str(dst))


def run(
    source_dir: Path,
    dest_root: Path,
    default_category: str,
    log_dir: Path,
    rules: list[Rule],
) -> tuple[dict[str, int], list[tuple[str, str]]]:
    moved_by_category: dict[str, int] = {}
    failures: list[tuple[str, str]] = []

    if not source_dir.exists():
        return moved_by_category, [(str(source_dir), "源目录不存在")]

    if not source_dir.is_dir():
        return moved_by_category, [(str(source_dir), "源路径不是目录")]

    for entry in sorted(source_dir.iterdir(), key=lambda p: (p.is_file(), p.name)):
        try:
            category = _pick_category(entry.name, rules, default_category)
            dest_dir = dest_root / category
            _move(entry, dest_dir / entry.name)
            moved_by_category[category] = moved_by_category.get(category, 0) + 1
        except Exception as e:
            failures.append((str(entry), f"{type(e).__name__}: {e}"))

    log_dir.mkdir(parents=True, exist_ok=True)
    today = _dt.date.today().isoformat()
    log_path = log_dir / f"整理-{today}.txt"

    total = sum(moved_by_category.values())
    lines: list[str] = []
    lines.append(f"时间: {today}")
    lines.append(f"源目录: {source_dir}")
    lines.append(f"目标根目录: {dest_root}")
    lines.append(f"移动条目数: {total}")
    lines.append("分类统计:")
    for k in sorted(moved_by_category.keys()):
        lines.append(f"- {k}: {moved_by_category[k]}")
    if failures:
        lines.append("失败项:")
        for p, err in failures:
            lines.append(f"- {p}: {err}")
    else:
        lines.append("失败项: 无")

    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return moved_by_category, failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="/workspace/待整理")
    parser.add_argument("--dest", default="/workspace/已整理")
    parser.add_argument("--default-category", default="其他")
    parser.add_argument("--log-dir", default="/workspace/已整理/_logs")
    args = parser.parse_args()

    moved, failures = run(
        source_dir=Path(args.source),
        dest_root=Path(args.dest),
        default_category=args.default_category,
        log_dir=Path(args.log_dir),
        rules=DEFAULT_RULES,
    )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
