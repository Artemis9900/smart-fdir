# 改造说明：smart-fdir

## 改造目标

在原始 `fdir` 的通配/后缀/大小过滤基础上，增加中文文件名模糊搜索和重复文件检测，并保持纯离线、无额外依赖。

## 新增与改动

1. 新增 `fuzzy_score`：NFKC 规范化、casefold、去分隔符后按精确/前缀/子串/按序子序列/SequenceMatcher 评分。
2. 新增 `fuzzy_search`：按分数降序排序，支持阈值、数量限制、后缀与大小过滤、JSON 输出。
3. 新增 `find_duplicates`：按大小预分组，再计算 SHA-256，返回重复组与可回收字节数；默认跳过空文件。
4. 新增 `duplicates` CLI 命令与 JSON 输出。
5. 后缀过滤改为大小写不敏感；新增 `--include-dirs`、`--limit`、`--json`。
6. `__init__.py` 不导入 `cli`，避免模块入口 RuntimeWarning。
7. `pyproject.toml` 为 `click` 增加依赖上界，并提供 `dev` 可选依赖。

## 未做/限制

- 不提供拼音匹配、内容检索或近似重复检测。
- 不做索引缓存与并行哈希。
- 不删除重复文件。

## 验证

- `python -m pytest -q`：19 个测试通过。
- 真实 CLI 示例：在中文文件名目录中检索 `预算表`，并检测出 2 个相同内容文件，报告可回收 22 字节。
