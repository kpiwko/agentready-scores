import sys
from pathlib import Path
from unittest.mock import patch, MagicMock
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "runner"))

from runner_lib import validate_token, collect_summary


class TestValidateToken:
    def test_valid_token(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        with patch("runner_lib.requests.get", return_value=mock_resp) as mock_get, \
             patch.dict("os.environ", {"GH_TOKEN": "ghp_valid123"}):
            assert validate_token() is True
            mock_get.assert_called_once()
            url = mock_get.call_args[0][0]
            assert url == "https://api.github.com/user"

    def test_expired_token(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 401
        with patch("runner_lib.requests.get", return_value=mock_resp), \
             patch.dict("os.environ", {"GH_TOKEN": "ghp_expired"}):
            assert validate_token() is False

    def test_missing_token(self):
        with patch.dict("os.environ", {}, clear=True):
            assert validate_token() is False

    def test_network_error(self):
        import requests as req
        with patch("runner_lib.requests.get", side_effect=req.ConnectionError), \
             patch.dict("os.environ", {"GH_TOKEN": "ghp_valid"}):
            assert validate_token() is False


class TestCollectSummary:
    def _write_yaml(self, path, org, repos):
        data = {"org": org, "repos": repos}
        with open(path, "w") as f:
            yaml.dump(data, f)

    def test_no_files(self, tmp_path):
        result = collect_summary(tmp_path)
        assert result["has_failures"] is False
        assert result["failed_count"] == 0
        assert result["failed_repos"] == ""
        assert result["inaccessible_count"] == 0

    def test_failures_only(self, tmp_path):
        self._write_yaml(tmp_path / "failed-myorg.yaml", "myorg", ["repo-a", "repo-b"])
        result = collect_summary(tmp_path)
        assert result["has_failures"] is True
        assert result["failed_count"] == 2
        assert "myorg/repo-a" in result["failed_repos"]
        assert "myorg/repo-b" in result["failed_repos"]
        assert result["inaccessible_count"] == 0

    def test_inaccessible_only(self, tmp_path):
        self._write_yaml(tmp_path / "inaccessible-myorg.yaml", "myorg", ["private-1"])
        result = collect_summary(tmp_path)
        assert result["has_failures"] is False
        assert result["failed_count"] == 0
        assert result["inaccessible_count"] == 1

    def test_both_types(self, tmp_path):
        self._write_yaml(tmp_path / "failed-orgA.yaml", "orgA", ["r1"])
        self._write_yaml(tmp_path / "inaccessible-orgA.yaml", "orgA", ["r2", "r3"])
        result = collect_summary(tmp_path)
        assert result["has_failures"] is True
        assert result["failed_count"] == 1
        assert result["inaccessible_count"] == 2

    def test_multiple_orgs(self, tmp_path):
        self._write_yaml(tmp_path / "failed-orgA.yaml", "orgA", ["r1"])
        self._write_yaml(tmp_path / "failed-orgB.yaml", "orgB", ["r2", "r3"])
        result = collect_summary(tmp_path)
        assert result["failed_count"] == 3

    def test_failed_repos_truncated_at_20(self, tmp_path):
        repos = [f"repo-{i}" for i in range(25)]
        self._write_yaml(tmp_path / "failed-bigorg.yaml", "bigorg", repos)
        result = collect_summary(tmp_path)
        assert result["failed_count"] == 25
        assert "and 5 more" in result["failed_repos"]

    def test_empty_repos_list(self, tmp_path):
        self._write_yaml(tmp_path / "failed-empty.yaml", "empty", [])
        result = collect_summary(tmp_path)
        assert result["has_failures"] is False
        assert result["failed_count"] == 0
