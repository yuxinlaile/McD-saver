"""MCP 工具契约快照与漂移检测。"""
import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
import mcp_contract  # noqa: E402


class TestBaseline:
    def test_baseline_has_35_sorted_tools(self):
        tools = mcp_contract.load_baseline()
        assert len(tools) == 35
        assert tools == sorted(set(tools))
        assert "calculate-price" in tools and "query-survey-coupon" in tools

    def test_load_baseline_accepts_bare_list(self, tmp_path):
        p = tmp_path / "baseline.json"
        p.write_text(json.dumps(["b", "a", "a"]), encoding="utf-8")
        assert mcp_contract.load_baseline(p) == ["a", "b"]

    def test_load_baseline_rejects_invalid(self, tmp_path):
        p = tmp_path / "bad.json"
        p.write_text(json.dumps({"foo": 1}), encoding="utf-8")
        with pytest.raises(ValueError):
            mcp_contract.load_baseline(p)


class TestDriftDetection:
    def test_extract_names_from_rpc_envelope(self):
        data = {"jsonrpc": "2.0", "result": {"tools": [
            {"name": "query-my-account"}, {"name": "calculate-price"}, {"name": "query-my-account"},
            {"description": "missing name"},
        ]}}
        assert mcp_contract.tool_names_from_response(data) == ["calculate-price", "query-my-account"]

    def test_extract_names_from_bare_list_and_invalid(self):
        assert mcp_contract.tool_names_from_response([{"name": "a"}, "bad"]) == ["a"]
        assert mcp_contract.tool_names_from_response("invalid") == []
        assert mcp_contract.tool_names_from_response({"result": "invalid"}) == []

    def test_diff_reports_added_and_removed(self):
        result = mcp_contract.diff_contract(["a", "b", "c"], ["b", "c", "d"])
        assert result == {"added": ["d"], "removed": ["a"], "common": ["b", "c"]}

    def test_main_show_and_diff_exit_codes(self, tmp_path, capsys):
        baseline = tmp_path / "base.json"
        baseline.write_text(json.dumps(["a", "b"]), encoding="utf-8")
        assert mcp_contract.main(["show", "--baseline", str(baseline), "--json"]) == 0
        assert '"toolCount": 2' in capsys.readouterr().out

        same = tmp_path / "same.json"
        same.write_text(json.dumps({"result": {"tools": [{"name": "b"}, {"name": "a"}]}}), encoding="utf-8")
        assert mcp_contract.main(["diff", "--from", str(same), "--baseline", str(baseline)]) == 0

        changed = tmp_path / "changed.json"
        changed.write_text(json.dumps({"result": {"tools": [{"name": "b"}, {"name": "c"}]}}), encoding="utf-8")
        assert mcp_contract.main(["diff", "--from", str(changed), "--baseline", str(baseline), "--json"]) == 1
        out = capsys.readouterr().out
        payload = json.loads(out[out.index("{"):])
        assert payload["added"] == ["c"] and payload["removed"] == ["a"]

        with pytest.raises(SystemExit) as exc:
            mcp_contract.main(["diff", "--baseline", str(baseline)])
        assert exc.value.code == 2
