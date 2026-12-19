# smart-fdir

本地文件检索工具：保留通配/后缀/大小过滤，新增中文文件名模糊搜索和递归重复文件检测。

## 功能

- `find`：
  - `--name` 通配匹配、`--suffix` 后缀、`--min-size`/`--max-size` 大小过滤；
  - `--query` 中文/英文文件名模糊搜索；
  - 模糊匹配使用 NFKC 规范化、大小写折叠和标点/空格去除，支持精确、前缀、子串、按序子序列和相似度评分；
  - `--min-score` 阈值、`--limit` 数量限制、`--json` 输出。
- `duplicates`：
  - 先按文件大小分组，再计算 SHA-256，减少大目录哈希开销；
  - 默认忽略 0 字节文件，可用 `--include-empty` 包含；
  - 输出重复组、重复文件数、可回收字节数、哈希和相对路径。
- 两个命令都递归扫描目录，并支持 `--json`。

## 安装

```bash
python -m pip install .
# 开发与测试
python -m pip install -e ".[dev]"
```

依赖上界：`click>=8.1,<9`。安装后命令为 `smart-fdir`，也可以使用 `python -m smart_fdir`。

## 使用示例（真实运行输出）

`examples/files` 包含中文报告名、全角英文文件名和两个内容相同的文件。

中文文件名模糊搜索：

```bash
python -m smart_fdir find examples/files --query 预算表
```

```text
 97.60	archive/预算表-副本.txt
 97.60	reports/预算表-副本.txt
 93.20	reports/2026_项目_预算表.xlsx
```

重复文件检测：

```bash
python -m smart_fdir duplicates examples/files
```

```text
Duplicate groups: 1 | files: 2 | reclaimable bytes: 22
[1] 22 bytes | wasted=22 | sha256=eb54f6701061...
    archive/预算表-副本.txt
    reports/预算表-副本.txt
```

按后缀精确检索并输出 JSON：

```bash
python -m smart_fdir find examples/files --suffix .md --json
```

```json
[
  "docs/ＡＢＣ报告.md",
  "reports/项目计划_2026.md"
]
```

## 与上游项目的关系

本仓库是独立重写，不是上游官方仓库，未复制上游源码。上游许可证为 MIT，版权归原作者所有：

- [VG-dev1/fdir](https://github.com/VG-dev1/fdir)（MIT）

本实现的 MIT 许可证见 [LICENSE](LICENSE)。

## 限制说明

- 中文模糊搜索基于文件名规范化与字符顺序，不提供拼音转写，搜索 `yusuan` 不会匹配 `预算`。
- 模糊搜索只比较文件名和去扩展名后的 stem，不搜索文件内容，也不索引文件路径中的目录名。
- 重复文件检测按完整内容 SHA-256 判定，不检测近似重复或相似文档。
- 会完整读取候选文件进行哈希；超大目录可能耗时，当前没有并行或缓存。
- 不删除重复文件，只输出分组和可回收空间估计。
- 符号链接按 `Path.is_file()` 语义跟随。

## 开发与测试

```bash
python -m pytest -q
```

实测结果：`19 passed`。
