"""按一份简单的规则文件，逐行检查 CSV 数据。

规则文件每行写一个字段，格式：
    字段名: 类型 选项...
类型可以是 str、int、float、date。
选项可以是：
    required        这一列必须有值
    optional        可以留空（默认）
    min=数字        数值下限（含）
    max=数字        数值上限（含）
    min_length=数字 字符串最短长度
    choices=a|b|c   只能是列出的几个值之一
以 # 开头的行是注释。
"""

import csv
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

TYPES = ("str", "int", "float", "date")


@dataclass
class Rule:
    name: str
    kind: str
    required: bool = False
    minimum: float | None = None
    maximum: float | None = None
    min_length: int | None = None
    choices: list[str] = field(default_factory=list)


@dataclass
class RowResult:
    line_no: int
    values: dict
    errors: list  # 每项是 (字段名, 中文说明)


def load_rules(path):
    """读规则文件，返回 Rule 列表。规则写错时抛出 ValueError。"""
    rules = []
    seen = set()
    for line_no, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if ":" not in line:
            raise ValueError(f"规则第 {line_no} 行缺少冒号: {raw}")
        name, rest = line.split(":", 1)
        name = name.strip()
        parts = rest.split()
        if not name or not parts:
            raise ValueError(f"规则第 {line_no} 行不完整: {raw}")
        kind = parts[0]
        if kind not in TYPES:
            raise ValueError(f"规则第 {line_no} 行的类型 {kind} 不认识，只能是 {', '.join(TYPES)}")
        if name in seen:
            raise ValueError(f"规则第 {line_no} 行重复定义了字段 {name}")
        seen.add(name)
        rule = Rule(name=name, kind=kind)
        for opt in parts[1:]:
            if opt == "required":
                rule.required = True
            elif opt == "optional":
                rule.required = False
            elif "=" in opt:
                key, value = opt.split("=", 1)
                if key in ("min", "max"):
                    if kind not in ("int", "float"):
                        raise ValueError(f"规则第 {line_no} 行: {key} 只能用在 int 或 float 上")
                    number = float(value)
                    if key == "min":
                        rule.minimum = number
                    else:
                        rule.maximum = number
                elif key == "min_length":
                    rule.min_length = int(value)
                elif key == "choices":
                    rule.choices = [c for c in value.split("|") if c]
                else:
                    raise ValueError(f"规则第 {line_no} 行的选项 {key} 不认识")
            else:
                raise ValueError(f"规则第 {line_no} 行的选项 {opt} 不认识")
        rules.append(rule)
    if not rules:
        raise ValueError("规则文件里没有字段")
    return rules


def convert(rule, text):
    """把文字转成规则要求的类型。失败时返回 (None, 错误说明)。"""
    if rule.kind == "str":
        return text, None
    if rule.kind == "int":
        try:
            return int(text), None
        except ValueError:
            return None, f"应该是整数，实际是 {text!r}"
    if rule.kind == "float":
        try:
            value = float(text)
        except ValueError:
            return None, f"应该是数字，实际是 {text!r}"
        if value != value or value in (float("inf"), float("-inf")):
            return None, f"应该是普通数字，实际是 {text!r}"
        return value, None
    if rule.kind == "date":
        try:
            return date.fromisoformat(text), None
        except ValueError:
            return None, f"应该是日期（如 2026-12-24），实际是 {text!r}"
    return None, f"不认识的类型 {rule.kind}"


def check_value(rule, text):
    """检查一个格子。返回 (转换后的值, 错误说明列表)。"""
    text = (text or "").strip()
    if text == "":
        if rule.required:
            return None, ["不能为空"]
        return None, []
    value, err = convert(rule, text)
    if err:
        return None, [err]
    errors = []
    if rule.minimum is not None and value < rule.minimum:
        errors.append(f"不能小于 {fmt_number(rule.minimum)}，实际是 {fmt_number(value)}")
    if rule.maximum is not None and value > rule.maximum:
        errors.append(f"不能大于 {fmt_number(rule.maximum)}，实际是 {fmt_number(value)}")
    if rule.min_length is not None and len(value) < rule.min_length:
        errors.append(f"长度至少 {rule.min_length}，实际是 {len(value)}")
    if rule.choices and text not in rule.choices:
        errors.append(f"只能是 {'、'.join(rule.choices)} 之一，实际是 {text!r}")
    return value, errors


def fmt_number(x):
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return str(x)


def check_csv(csv_path, rules):
    """逐行检查 CSV。返回 (结果列表, 表头问题列表)。"""
    results = []
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        header_problems = [f"缺少列: {r.name}" for r in rules if r.name not in header]
        extra = [h for h in header if h not in {r.name for r in rules}]
        for line_no, rec in enumerate(reader, start=2):
            values = {}
            errors = []
            for rule in rules:
                if rule.name not in header:
                    if rule.required:
                        errors.append((rule.name, "整列缺失"))
                    continue
                value, errs = check_value(rule, rec.get(rule.name))
                values[rule.name] = value
                for e in errs:
                    errors.append((rule.name, e))
            if None in rec:
                errors.append(("(整行)", "这一行的格子数比表头多"))
            results.append(RowResult(line_no=line_no, values=values, errors=errors))
    notes = header_problems + [f"规则里没有的列（不检查）: {h}" for h in extra]
    return results, notes


def format_report(csv_path, rules_path, rules, results, notes):
    lines = [f"数据: {csv_path}", f"规则: {rules_path}（{len(rules)} 个字段）"]
    for n in notes:
        lines.append("表头提示: " + n)
    ok = 0
    for r in results:
        if r.errors:
            lines.append(f"第 {r.line_no} 行 不通过")
            for name, msg in r.errors:
                lines.append(f"    {name}: {msg}")
        else:
            ok += 1
            shown = ", ".join(f"{k}={v}" for k, v in r.values.items())
            lines.append(f"第 {r.line_no} 行 通过  {shown}")
    lines.append("")
    lines.append(f"共 {len(results)} 行：通过 {ok} 行，不通过 {len(results) - ok} 行")
    counts = {}
    for r in results:
        for name, _ in r.errors:
            counts[name] = counts.get(name, 0) + 1
    if counts:
        summary = "，".join(f"{k} {v} 处" for k, v in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))
        lines.append("出错字段统计: " + summary)
    return "\n".join(lines)
