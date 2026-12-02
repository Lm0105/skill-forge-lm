#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""skill-forge-lm 构建脚本：一键产出符合规范的模块化技能骨架。

用法:
    python scaffold.py <skill-slug> [--path <输出目录>] [--display-name <中文名>]
                       [--description <描述>] [--tags 标签1,标签2]

默认输出目录: ~/.workbuddy/skills/
仅用标准库；产物一律 UTF-8 无 BOM；已存在同名目录时拒绝执行（防覆盖）。
"""
import argparse
import re
import sys
from pathlib import Path

SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F02F\U00002190-\U000021FF]"
)

SKILL_TEMPLATE = """---
slug: {slug}
name: {slug}
displayName: {display_name}
description: {description}
version: 1.0.0
tags:
{tags}
agent_created: true
---

# Skill · {display_name}（{slug}）

> **定位**：<一句话说明本技能做什么>
> **触发词**：<触发词1>「<词>」、<触发词2>「<词>」
> **铁律**：<本技能不可违反的 1-3 条规则>

---

## 模块挂载表（按阶段加载，禁止一次全读）

| 阶段 | 加载模块 | 职责 |
|------|----------|------|
| 阶段1 | `references/<模块>.md` | <职责> |
| 阶段2 | `scripts/<脚本>.py` | <职责> |

---

## 核心流程

<!-- TODO: 按模块化铁律改写：SKILL.md 只留编排逻辑与流程主干，细节下沉 references/ -->

1. <步骤1>
2. <步骤2>

## 禁止事项

- ❌ <禁止事项1>
"""

UPGRADE_TEMPLATE = """# 变更台账 · {display_name}（{slug}）

> 本文件为唯一版本权威源；改版先改台账，版本号不进文件名。

## 成功判据

> S1 需求确认阶段填写：≤3 条可计数标准，禁「好用」「顺畅」类形容词。用户明示跳过产品经理补问时，改写为「未定义（用户明示跳过 PM 补问）」。

- [ ] TODO: 判据1（可计数）
- [ ] TODO: 判据2
- [ ] TODO: 判据3

## 变更台账

| 版本 | 日期 | 变更点 | 操作人 |
|------|------|--------|--------|
| 1.0.0 | {date} | 初始骨架 | skill-forge-lm |
"""

REF_TEMPLATE = """# 模块 · <模块名>（<加载阶段>）

> 何时加载：<阶段/条件>。单一职责，只写本模块范围内的知识。

<!-- TODO: 填充本模块内容 -->
"""

SCRIPT_TEMPLATE = '''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""<脚本用途说明>

用法: python {script_name} <参数说明>
仅用标准库。
"""
import sys


def main() -> int:
    # TODO: 实现脚本逻辑
    print("TODO: not implemented")
    return 1


if __name__ == "__main__":
    sys.exit(main())
'''

LEARNINGS_TEMPLATE = """# 经验沉淀与自迭代（learnings · 统一规范 v1）

> 目标：把使用中的可复用经验固化为本技能的持续改进，且不变坏（改动可追溯、可回退）。
> 分级晋级 / 边界铁律 / 桥接规则为全 skill 统一，不得擅自改动；触发时机按本技能实际裁剪。

## 一、经验采集（触发时机）

<!-- TODO: 首次真实运行后，按本技能实际流程填 1-3 个采集时点 -->

## 二、经验条目 schema

```
- [L<级别>] <日期> <一句话概括>
  问题：<原始问题与证据>
  修正：<改了什么（模块/逻辑/参数）>
  效果：<验证证据（计数/比对/检索/链路之一）>
  触发次数：<n>（固化后不再计数）
  状态：L1 观察 / L2 候选固化 / 已固化·待验证 / 已固化（指向固化位置）/ superseded（指向新条目）
```

## 三、分级与晋级规则

| 级别 | 判定 | 动作 |
|---|---|---|
| L1 观察 | 单次偶发（首次出现） | 仅记录，不改任何模块 |
| L2 候选固化 | 同一条目触发 ≥2 次 | 生成固化提案，呈报用户确认 |
| L3 用户反馈 | 用户修改意见/否决理由 | 视为已验证 1 次；再复现 1 次即达 L2 |

## 四、固化执行

1. 按条目所述改对应模块（修 A 只修 A）；SemVer：微调 = patch、新增机制 = minor；upgrade.md 登记变更行
2. 固化验证门：固化后以真实任务或校验脚本复跑验证，先标「已固化·待验证」，通过后才转「已固化」

## 五、边界（防失控）

1. 未经用户确认的 L2 提案不直接改模块
2. 固化改动不得超出经验条目所述范围
3. 新旧经验冲突：并列记录 + 提报用户裁决，不自动判优
4. 本模块不触发发布；发布走 skillhub-releaser 审核门禁
5. 修订与失效治理：被取代条目标注 superseded 保留原文；90 天无触发 L1 条目移入「归档」节

## 六、经验库

（空——首条经验待首次真实运行后采集）

## 七、桥接全局教训库（可选）

工具/环境类通用条目写入时同步：

```bash
python -m reflection_compound log --type learning \\
  --summary "..." --pattern "skill:<slug>:<key>" \\
  --area "skill:<slug>" --next-action "..."
```

## 归档

（空）
"""


def fail(msg: str) -> None:
    print(f"[scaffold] 错误: {msg}")
    sys.exit(1)


def write_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content.encode("utf-8"))  # UTF-8 无 BOM


def main() -> int:
    parser = argparse.ArgumentParser(description="产出模块化技能骨架")
    parser.add_argument("slug", help="技能 slug（英文小写连字符）")
    parser.add_argument("--path", default=None, help="输出根目录")
    parser.add_argument("--display-name", default=None, help="中文显示名")
    parser.add_argument("--description", default=None, help="技能描述")
    parser.add_argument("--tags", default="工具链", help="逗号分隔标签")
    args = parser.parse_args()

    slug = args.slug.strip()
    if not SLUG_RE.match(slug):
        fail(f"slug 不合规（需英文小写+连字符）: {slug}")
    if len(slug) > 64:
        fail("slug 过长（>64 字符）")

    root = Path(args.path).expanduser() if args.path else Path.home() / ".workbuddy" / "skills"
    skill_dir = root / slug
    if skill_dir.exists():
        fail(f"目录已存在，拒绝覆盖: {skill_dir}")

    display = args.display_name or slug
    desc = args.description or "<一句话描述：功能 + 触发场景 + 边界>"
    tags = "\n".join(f"  - {t.strip()}" for t in args.tags.split(",") if t.strip())
    date = __import__("datetime").date.today().isoformat()

    for name in [slug, display]:
        if EMOJI_RE.search(name):
            fail(f"名称含 emoji，禁止: {name}")

    write_file(skill_dir / "SKILL.md", SKILL_TEMPLATE.format(slug=slug, display_name=display, description=desc, tags=tags))
    write_file(skill_dir / "upgrade.md", UPGRADE_TEMPLATE.format(slug=slug, display_name=display, date=date))
    write_file(skill_dir / "references" / "example-module.md", REF_TEMPLATE)
    write_file(skill_dir / "references" / "learnings.md", LEARNINGS_TEMPLATE)
    write_file(skill_dir / "scripts" / "example-script.py", SCRIPT_TEMPLATE.format(script_name="example-script.py"))
    (skill_dir / "assets").mkdir(parents=True, exist_ok=True)
    (skill_dir / "assets" / ".gitkeep").write_bytes(b"")

    print(f"[scaffold] 骨架已生成: {skill_dir}")
    print("[scaffold] 结构: SKILL.md + upgrade.md + references/ + scripts/ + assets/")
    print("[scaffold] 待填: upgrade.md 的「成功判据」节（≤3 条可计数标准，S1 结论）")
    print("[scaffold] 下一步: 填充各模块 TODO，然后运行 validate.py 校验")
    return 0


if __name__ == "__main__":
    sys.exit(main())
