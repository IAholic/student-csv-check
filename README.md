# 学生版 CSV 行检查

这是 2026-12-24 中午从 GitHub Trending 选出的学习小项目。借鉴的是今日榜第 2 名（Python 今日榜也是第 2 名）[pydantic/pydantic](https://github.com/pydantic/pydantic) 的思路：先说明每个字段应该是什么类型、满足什么条件，再让程序逐条检查数据，把不合格的地方一条条指出来。

代码是新写的，没有复制 pydantic 的程序。只用 Python 标准库，运行时不联网，普通电脑就能跑。

## 它做什么

输入两样东西：

1. 一份 CSV 数据，比如一张成绩表。
2. 一份规则文件，每行写一个字段的要求。

然后逐行检查，输出每一行是通过还是不通过；不通过时写出是哪个字段、为什么。最后统计一共多少行通过、哪些字段出错最多。

规则文件的写法：

```
字段名: 类型 选项...
```

- 类型：`str`、`int`、`float`、`date`（日期写成 2026-12-24 这种形式）。
- 选项：`required`（不能为空）、`optional`（可以留空，默认）、`min=数字`、`max=数字`、`min_length=数字`、`choices=a|b|c`。
- `#` 开头的是注释。

示例规则在 [rules/scores.rules](rules/scores.rules)：

```
name: str required min_length=1
subject: str required choices=语文|数学|英语
score: float required min=0 max=100
exam_date: date required
seat: int optional min=1
```

## 怎么运行

```bash
cd student-csv-check
python3 -m rowcheck data/scores.csv rules/scores.rules
python3 -m unittest discover -s tests -v
```

退出码：全部通过是 0，有行不通过是 1，文件读不到或规则写错是 2。加 `--out 文件名` 可以把报告另存一份。

实际输出在 [demo/demo-output.txt](demo/demo-output.txt)，测试输出在 [demo/test-output.txt](demo/test-output.txt)。10 个测试全部通过。

## 数据

[data/scores.csv](data/scores.csv) 是自己编的一张成绩表，10 行，里面故意放了几种常见错误：分数超过 100、分数是负数、分数写成文字、分数空着、姓名空着、科目不在范围内、日期格式不对、日期月份不存在、座位号是 0。姓名是虚构的。

## 实际结果

10 行里通过 2 行（第 2 行小明、第 10 行小杰），不通过 8 行。出错字段统计：score 4 处，exam_date 2 处，name、seat、subject 各 1 处。

| 行 | 数据里的问题 | 学生版的提示 |
|---:|---|---|
| 3 | 分数 105 | score: 不能大于 100，实际是 105 |
| 4 | 姓名空、分数 abc | name: 不能为空；score: 应该是数字，实际是 'abc' |
| 5 | 分数空 | score: 不能为空 |
| 6 | 科目 物理 | subject: 只能是 语文、数学、英语 之一 |
| 7 | 日期 2026/12/20 | exam_date: 应该是日期（如 2026-12-24） |
| 8 | 座位号 0 | seat: 不能小于 1，实际是 0 |
| 9 | 分数 -3 | score: 不能小于 0，实际是 -3 |
| 11 | 日期 2026-13-01 | exam_date: 应该是日期（如 2026-12-24） |

## 和 pydantic 对照

在本机装了 pydantic 2.14.4，用同样的五个字段写了一个 pydantic 模型，检查同一份成绩表。两边的结论逐行一致：同样是第 2 行和第 10 行通过，其余 8 行不通过，而且每一行指出的出错字段也一样。区别在提示文字：pydantic 用英文错误类型，比如 `less_than_equal`、`float_parsing`；学生版用中文说明，并带上实际值。

## 和 pydantic 的差别

pydantic 是一个完整的库：用 Python 类型标注定义模型，支持嵌套模型、自定义校验函数、JSON 读写等，核心部分用 Rust 写成。这个学生版只做最小的一块：读规则文件、转换类型、检查范围和取值、报告错误。它用规则文件而不是类型标注来描述要求，是为了让刚学 Python 的同学不用先学类型标注也能用。

## 可以继续练的地方

- 加一个 `max_length` 选项。
- 检查重复行，比如同一个学生同一科目出现两次。
- 把不通过的行单独导出成一个 CSV，方便修改。

## 局限

- 日期只接受 `YYYY-MM-DD` 一种写法。
- 规则文件的语法很简单，不支持嵌套或字段之间的关系。
- 示例数据是编的，只用来演示检查效果。
