#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""skill-forge-lm 校验脚本：对技能目录执行 dry-run 检查，输出检查报告。

用法:
    python validate.py <skill目录> [--strict]

检查项:
  A 结构: SKILL.md 存在、模块化目录（references/scripts/assets 至少其二）
  B Front Matter: 六字段齐备（slug/name/displayName/description/version/tags）
                   + agent_created: true；slug 合规且与 name 一致
  C 版本: 严格 SemVer X.Y.Z
  D 编码: 全部文本文件 UTF-8 无 BOM
  E 文件名: 无 emoji、无空格
  F 台账: upgrade.md 存在（--strict 时必过）
          upgrade.md 含「## 成功判据」节且已填结论（--strict 时必过）

仅用标准库，手动解析 front matter（不依赖 PyYAML）。
"""
import argparse
import re
import sys
from pathlib import Path

SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(-[0-9A-Za-z.-]+)?$")
SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F02F\U00002190-\U000021FF]"
)
REQUIRED_FIELDS = ["slug", "name", "displayName", "description", "version", "tags"]
TEXT_EXTS = {".md", ".py", ".txt", ".yaml", ".yml", ".json", ".html", ".css", ".js", ".toml"}


class Report:
    def __init__(self) -> None:
        self.items: list[tuple[str, str, str]] = []  # (级别, 编号, 说明)

    def add(self, level: str, code: str, msg: str) -> None:
        self.items.append((level, code, msg))

    @property
    def fails(self) -> int:
        return sum(1 for lvl, _, _ in self.items if lvl == "FAIL")


def parse_front_matter(text: str) -> tuple[dict, list[str]]:
    """手动解析 YAML front matter，返回 (字段表, 错误列表)。仅支持平铺键值与 tags 列表。"""
    fields: dict[str, str | list[str]] = {}
    errors: list[str] = []
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        errors.append("缺少 YAML front matter 起始标记 ---")
        return fields, errors
    try:
        end = lines.index("---", 1)
    except ValueError:
        errors.append("缺少 YAML front matter 结束标记 ---")
        return fields, errors
    current_list_key = None
    for line in lines[1:end]:
        if not line.strip() or line.strip().startswith("#"):
            continue
        stripped = line.strip()
        if stripped.startswith("- ") and current_list_key:
            fields[current_list_key].append(stripped[2:].strip())
            continue
        if ":" not in line:
            errors.append(f"front matter 行无法解析: {line!r}")
            continue
        key, _, value = line.partition(":")
        key = key.strip()
        value = value.strip()
        if value == "":
            fields[key] = []
            current_list_key = key
        else:
            current_list_key = None
            fields[key] = value.strip("\"'")
    return fields, errors


def iter_files(skill_dir: Path):
    for p in sorted(skill_dir.rglob("*")):
        if p.is_file():
            yield p


def check_criteria(up_text: str) -> tuple[bool, str]:
    """判读 upgrade.md 的「## 成功判据」节是否已填实质结论。

    只看节内非引用（非 > 开头）条目，避免注释说明中的「未定义」字样造成假通过。
    返回 (是否通过, 说明)。
    """
    body: list[str] = []
    in_sec = False
    for line in up_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            in_sec = stripped == "## 成功判据"
            continue
        if in_sec and stripped and not stripped.startswith(">"):
            body.append(stripped)
    if not body:
        return False, "「## 成功判据」节为空，无判据条目"
    checked = [l for l in body if re.match(r"- \[[xX]\]", l)]
    todo = [l for l in body if l.startswith("- [ ]") and "TODO" in l]
    undefined = [l for l in body if "未定义" in l and not l.startswith("- [ ]")]
    if checked and not todo:
        return True, f"成功判据已落盘（{len(checked)} 条）"
    if checked and todo:
        return False, f"成功判据部分未填（已完成 {len(checked)} 条，TODO 占位 {len(todo)} 条）"
    if todo:
        return False, "成功判据仍为 TODO 占位，未填 S1 结论"
    if undefined:
        return True, "成功判据标注为未定义（用户明示跳过 PM 补问）"
    return False, "成功判据既无已完成条目，也未标注未定义"


def main() -> int:
    parser = argparse.ArgumentParser(description="技能 dry-run 校验")
    parser.add_argument("skill_dir", help="技能目录路径")
    parser.add_argument("--strict", action="store_true", help="严格模式：警告亦计失败")
    args = parser.parse_args()

    skill_dir = Path(args.skill_dir).expanduser().resolve()
    rpt = Report()

    # A 结构
    skill_md = skill_dir / "SKILL.md"
    if not skill_dir.is_dir() or not skill_md.is_file():
        rpt.add("FAIL", "A1", f"SKILL.md 不存在: {skill_md}")
        emit(rpt, args.strict)
        return 1
    rpt.add("PASS", "A1", "SKILL.md 存在")
    subdirs = [d.name for d in skill_dir.iterdir() if d.is_dir()]
    has_modules = sum(1 for d in subdirs if d in {"references", "scripts", "assets"})
    if has_modules >= 2:
        rpt.add("PASS", "A2", f"模块化目录齐备: {subdirs}")
    else:
        rpt.add("FAIL", "A2", f"模块化目录不足（references/scripts/assets 至少其二）: {subdirs}")

    text = skill_md.read_text(encoding="utf-8", errors="replace")

    # B Front Matter
    fields, fm_errors = parse_front_matter(text)
    for e in fm_errors:
        rpt.add("FAIL", "B0", e)
    missing = [f for f in REQUIRED_FIELDS if f not in fields or fields[f] in ("", [])]
    if missing:
        rpt.add("FAIL", "B1", f"六字段缺失或为空: {missing}")
    else:
        rpt.add("PASS", "B1", "六字段齐备")
    if fields.get("agent_created") is True or fields.get("agent_created") == "true":
        rpt.add("PASS", "B2", "agent_created: true")
    else:
        rpt.add("FAIL", "B2", "缺少 agent_created: true（平台 skill_manage 依赖）")

    slug = str(fields.get("slug", ""))
    name = str(fields.get("name", ""))
    if not SLUG_RE.match(slug):
        rpt.add("FAIL", "B3", f"slug 不合规（英文小写连字符）: {slug!r}")
    elif slug != name:
        rpt.add("FAIL", "B4", f"name 与 slug 不一致: {name!r} != {slug!r}")
    else:
        rpt.add("PASS", "B3", "slug 合规且与 name 一致")
    if slug and skill_dir.name != slug:
        rpt.add("FAIL", "B5", f"目录名与 slug 不一致: {skill_dir.name!r}")

    # C 版本
    version = str(fields.get("version", ""))
    if SEMVER_RE.match(version):
        rpt.add("PASS", "C1", f"SemVer 合规: {version}")
    else:
        rpt.add("FAIL", "C1", f"version 非 SemVer X.Y.Z: {version!r}")

    # D 编码 + E 文件名
    bad_bom, bad_names = [], []
    for p in iter_files(skill_dir):
        if p.suffix.lower() in TEXT_EXTS:
            head = p.read_bytes()[:3]
            if head == b"\xef\xbb\xbf":
                bad_bom.append(str(p.relative_to(skill_dir)))
        if EMOJI_RE.search(p.name) or " " in p.name:
            bad_names.append(str(p.relative_to(skill_dir)))
    if bad_bom:
        rpt.add("FAIL", "D1", f"UTF-8 BOM 文件: {bad_bom}")
    else:
        rpt.add("PASS", "D1", "文本文件均为 UTF-8 无 BOM")
    if bad_names:
        rpt.add("FAIL", "E1", f"文件名含 emoji 或空格: {bad_names}")
    else:
        rpt.add("PASS", "E1", "文件名合规")

    # F 台账
    upgrade = skill_dir / "upgrade.md"
    if upgrade.is_file():
        rpt.add("PASS", "F1", "变更台账 upgrade.md 存在")
        up_text = upgrade.read_text(encoding="utf-8", errors="replace")
        soft = "FAIL" if args.strict else "WARN"
        if "## 成功判据" not in up_text:
            rpt.add(soft, "F2", "upgrade.md 缺「## 成功判据」节（S1 结论须落盘）")
        else:
            ok, msg = check_criteria(up_text)
            rpt.add("PASS" if ok else soft, "F2", msg)
    elif args.strict:
        rpt.add("FAIL", "F1", "变更台账 upgrade.md 缺失（strict）")
    else:
        rpt.add("WARN", "F1", "变更台账 upgrade.md 缺失（非 strict，仅警告）")

    emit(rpt, args.strict)
    return 1 if rpt.fails > 0 else 0


def emit(rpt: Report, strict: bool) -> None:
    print("=" * 56)
    print("skill-forge-lm validate · dry-run 检查报告")
    print("=" * 56)
    for level, code, msg in rpt.items:
        print(f"[{level}] {code} {msg}")
    n_fail = rpt.fails
    n_warn = sum(1 for lvl, _, _ in rpt.items if lvl == "WARN")
    if strict:
        n_fail += n_warn
    print("-" * 56)
    verdict = "通过 ✅" if n_fail == 0 else f"未通过 ❌（FAIL={rpt.fails}, WARN={n_warn}）"
    print(f"结论: {verdict}")


if __name__ == "__main__":
    sys.exit(main())
