import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "runner"))

from runner_lib import AssessmentResult, check_repo_access, run_batch


class TestAssessmentResult:
    def test_dataclass_fields(self):
        r = AssessmentResult(
            repo="my-repo",
            status="failed",
            category="clone_failure",
            message="fatal: not found",
            output_path="",
        )
        assert r.repo == "my-repo"
        assert r.status == "failed"
        assert r.category == "clone_failure"
        assert r.message == "fatal: not found"
        assert r.output_path == ""

    def test_succeeded_result(self):
        r = AssessmentResult(
            repo="good-repo",
            status="succeeded",
            category="",
            message="",
            output_path="/tmp/result.json",
        )
        assert r.status == "succeeded"
        assert r.output_path == "/tmp/result.json"


class TestCheckRepoAccess:
    def test_accessible_repo(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        with patch("runner_lib.requests.head", return_value=mock_resp) as mock_head:
            assert check_repo_access("myorg", "myrepo") == "accessible"
            mock_head.assert_called_once()
            url = mock_head.call_args[0][0]
            assert url == "https://api.github.com/repos/myorg/myrepo"

    def test_forbidden_repo(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 403
        with patch("runner_lib.requests.head", return_value=mock_resp):
            assert check_repo_access("myorg", "forbidden-repo") == "forbidden"

    def test_not_found_repo(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 404
        with patch("runner_lib.requests.head", return_value=mock_resp):
            assert check_repo_access("myorg", "missing-repo") == "not_found"

    def test_network_error_returns_not_found(self):
        import requests as req
        with patch("runner_lib.requests.head", side_effect=req.ConnectionError):
            assert check_repo_access("myorg", "myrepo") == "not_found"

    def test_uses_gh_token(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        with patch("runner_lib.requests.head", return_value=mock_resp) as mock_head, \
             patch.dict("os.environ", {"GH_TOKEN": "tok123"}):
            check_repo_access("o", "r")
            headers = mock_head.call_args[1]["headers"]
            assert headers["Authorization"] == "Bearer tok123"

    def test_no_token_still_works(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        with patch("runner_lib.requests.head", return_value=mock_resp) as mock_head, \
             patch.dict("os.environ", {}, clear=True):
            check_repo_access("o", "r")
            headers = mock_head.call_args[1]["headers"]
            assert "Authorization" not in headers


class TestRunBatchInaccessible:
    def test_inaccessible_repos_separated(self, tmp_path):
        with patch("runner_lib.assess_repo") as mock_assess:
            mock_assess.side_effect = lambda org, repo, out: {
                "accessible": str(tmp_path / "result.json"),
                "private": "skipped:inaccessible",
            }[repo]

            succeeded, failed, inaccessible = run_batch(
                org="myorg",
                repos=["accessible", "private"],
                output_dir=tmp_path,
                workers=1,
                retries=0,
            )

            assert succeeded == ["accessible"]
            assert failed == []
            assert inaccessible == ["private"]

    def test_inaccessible_repos_not_retried(self, tmp_path):
        call_count = {"private": 0}

        def side_effect(org, repo, out):
            if repo == "private":
                call_count["private"] += 1
                return "skipped:inaccessible"
            return str(tmp_path / "result.json")

        with patch("runner_lib.assess_repo", side_effect=side_effect):
            _, _, inaccessible = run_batch(
                org="myorg",
                repos=["private"],
                output_dir=tmp_path,
                workers=1,
                retries=3,
            )

            assert inaccessible == ["private"]
            assert call_count["private"] == 1
