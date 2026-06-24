import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "runner"))

from runner_lib import validate_token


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
