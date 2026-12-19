from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from click.testing import CliRunner

from smart_fdir.cli import main
from smart_fdir.core import (
    find_duplicates,
    fuzzy_score,
    fuzzy_search,
    normalize_text,
    search,
)

ROOT = Path(__file__).resolve().parents[1]


def make_tree(root: Path) -> None:
    (root / "src").mkdir()
    (root / "src" / "a.py").write_text("print(1)", encoding="utf-8")
    (root / "src" / "b.txt").write_text("hello", encoding="utf-8")
    (root / "docs.md").write_text("# Docs", encoding="utf-8")


def make_chinese_tree(root: Path) -> None:
    (root / "reports").mkdir(parents=True)
    (root / "reports" / "2026_项目_预算表.xlsx").write_text("budget", encoding="utf-8")
    (root / "reports" / "项目计划_2026.md").write_text("plan", encoding="utf-8")
    (root / "reports" / "预算说明.txt").write_text("notes", encoding="utf-8")
    (root / "reports" / "random.txt").write_text("other", encoding="utf-8")


def test_normalize_text_nfkc_and_separators():
    assert normalize_text("ＡＢＣ_项目 预算-表.txt") == "abc项目预算表txt"


def test_search_suffix_glob_and_size(tmp_path: Path):
    make_tree(tmp_path)
    py_files = search(tmp_path, suffix=".py")
    assert [path.name for path in py_files] == ["a.py"]
    assert [path.name for path in search(tmp_path, name_glob="b.*")] == ["b.txt"]
    assert [path.name for path in search(tmp_path, suffix=".txt", min_size=3)] == ["b.txt"]
    assert search(tmp_path, suffix=".txt", max_size=2) == []


def test_search_include_dirs(tmp_path: Path):
    make_tree(tmp_path)
    assert not any(path.is_dir() for path in search(tmp_path))
    dirs = search(tmp_path, include_dirs=True)
    assert any(path.name == "src" for path in dirs)


def test_fuzzy_score_exact_substring_and_subsequence():
    assert fuzzy_score("预算表", "预算表") == 100.0
    assert fuzzy_score("预算", "2026_项目_预算表.xlsx") > 85
    assert fuzzy_score("项目预算", "2026_项目计划_预算表.xlsx") >= 70
    assert fuzzy_score("预算项目", "2026_项目计划_预算表.xlsx") < 55


def test_fuzzy_score_fullwidth_normalization():
    score = fuzzy_score("ＡＢＣ报告", "abc_报告_2026.txt")
    assert score > 80


def test_fuzzy_search_ranks_relevant_chinese_files(tmp_path: Path):
    make_chinese_tree(tmp_path)
    hits = fuzzy_search(tmp_path, "预算表")
    assert hits
    assert hits[0].path.name == "2026_项目_预算表.xlsx"
    assert hits[0].score > 90
    assert all("预算" in hit.path.name or hit.score < 100 for hit in hits)


def test_fuzzy_search_limit_and_threshold(tmp_path: Path):
    make_chinese_tree(tmp_path)
    hits = fuzzy_search(tmp_path, "预算", limit=1)
    assert len(hits) == 1
    assert fuzzy_search(tmp_path, "完全不相关zzz", min_score=99) == []


def test_find_duplicates_identical_and_different(tmp_path: Path):
    (tmp_path / "a.txt").write_text("same content", encoding="utf-8")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.txt").write_text("same content", encoding="utf-8")
    (tmp_path / "c.txt").write_text("other content", encoding="utf-8")
    groups = find_duplicates(tmp_path)
    assert len(groups) == 1
    assert [path.name for path in groups[0].paths] == ["a.txt", "b.txt"]
    assert groups[0].size == len("same content")
    assert groups[0].wasted_bytes == len("same content")


def test_find_duplicates_size_prefilter_avoids_false_positive(tmp_path: Path):
    (tmp_path / "a.txt").write_text("abc", encoding="utf-8")
    (tmp_path / "b.txt").write_text("xyz", encoding="utf-8")
    assert find_duplicates(tmp_path) == []


def test_find_duplicates_empty_files(tmp_path: Path):
    (tmp_path / "a.txt").write_text("", encoding="utf-8")
    (tmp_path / "b.txt").write_text("", encoding="utf-8")
    assert find_duplicates(tmp_path) == []
    groups = find_duplicates(tmp_path, include_empty=True)
    assert len(groups) == 1
    assert groups[0].size == 0


def test_find_duplicates_min_size(tmp_path: Path):
    (tmp_path / "a.txt").write_text("12345", encoding="utf-8")
    (tmp_path / "b.txt").write_text("12345", encoding="utf-8")
    assert find_duplicates(tmp_path, min_size=6) == []
    assert len(find_duplicates(tmp_path, min_size=5)) == 1


def test_cli_find_plain_and_json(tmp_path: Path):
    make_tree(tmp_path)
    result = CliRunner().invoke(main, ["find", str(tmp_path), "--suffix", ".py"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "src/a.py"

    result = CliRunner().invoke(main, ["find", str(tmp_path), "--suffix", ".txt", "--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == ["src/b.txt"]


def test_cli_find_chinese_query(tmp_path: Path):
    make_chinese_tree(tmp_path)
    result = CliRunner().invoke(main, ["find", str(tmp_path), "--query", "预算表"])
    assert result.exit_code == 0, result.output
    assert "报告" not in result.output
    assert "2026_项目_预算表.xlsx" in result.output


def test_cli_find_query_json(tmp_path: Path):
    make_chinese_tree(tmp_path)
    result = CliRunner().invoke(main, ["find", str(tmp_path), "--query", "预算", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload
    assert all({"path", "score"} <= set(row.keys()) for row in payload)


def test_cli_find_mutually_exclusive_options(tmp_path: Path):
    result = CliRunner().invoke(main, ["find", str(tmp_path), "--name", "*.py", "--query", "a"])
    assert result.exit_code != 0
    assert "mutually exclusive" in result.output


def test_cli_find_no_matches(tmp_path: Path):
    (tmp_path / "a.txt").write_text("x", encoding="utf-8")
    result = CliRunner().invoke(main, ["find", str(tmp_path), "--suffix", ".py"])
    assert result.exit_code == 0, result.output
    assert "No matches" in result.output


def test_cli_duplicates_text_and_json(tmp_path: Path):
    (tmp_path / "a.txt").write_text("same", encoding="utf-8")
    (tmp_path / "b.txt").write_text("same", encoding="utf-8")
    runner = CliRunner()
    result = runner.invoke(main, ["duplicates", str(tmp_path)])
    assert result.exit_code == 0, result.output
    assert "Duplicate groups: 1" in result.output
    assert "reclaimable bytes: 4" in result.output

    result = runner.invoke(main, ["duplicates", str(tmp_path), "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload[0]["paths"] == ["a.txt", "b.txt"]
    assert len(payload[0]["sha256"]) == 64


def test_cli_duplicates_none(tmp_path: Path):
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    (tmp_path / "b.txt").write_text("b", encoding="utf-8")
    result = CliRunner().invoke(main, ["duplicates", str(tmp_path)])
    assert result.exit_code == 0, result.output
    assert "No duplicate files" in result.output


def test_help_and_module_entry():
    result = CliRunner().invoke(main, ["--help"])
    assert result.exit_code == 0
    assert "duplicates" in result.output
    run = subprocess.run(
        [sys.executable, "-W", "error::RuntimeWarning", "-m", "smart_fdir", "--help"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert run.returncode == 0, run.stderr
    assert "find" in run.stdout
