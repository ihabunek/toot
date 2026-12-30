from unittest.mock import patch

import pytest
from click.testing import CliRunner

from toot.cli import Context, TootObj
from toot.cli.timelines import notifications


@pytest.mark.parametrize("args, limit", [
    ([], 20),
    (["--limit", "1"], 1),
    (["-l", "50", "--json"], 50),
])
def test_notification_limit(args, limit):
    obj = TootObj(test_ctx=Context(app=None))
    with patch("toot.http.get") as get:
        get.return_value.json.return_value = []
        get.return_value.text = "[]"
        result = CliRunner().invoke(
            notifications, ["-t", "mention", "-e", "favourite", *args], obj=obj
        )

    assert result.exit_code == 0, result.output
    get.assert_called_once_with(None, None, "/api/v1/notifications", {
        "types[]": ("mention",), "exclude_types[]": ("favourite",), "limit": limit,
    })
    assert result.output.strip() == ("[]" if "--json" in args else "You have no notifications")


@pytest.mark.parametrize("limit", ["0", "-1"])
def test_invalid_notification_limit(limit):
    with patch("toot.http.get") as get:
        result = CliRunner().invoke(notifications, ["--limit", limit])

    assert result.exit_code == 2
    assert "Invalid value" in result.output
    get.assert_not_called()
