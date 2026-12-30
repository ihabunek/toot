from unittest.mock import Mock

import pytest
from click.testing import CliRunner

from toot.cli import Context, TootObj
from toot.cli.post import post
from toot.exceptions import ApiError


@pytest.fixture
def draft(tmp_path, monkeypatch):
    monkeypatch.setattr("tempfile.gettempdir", lambda: str(tmp_path))
    return tmp_path / ".status.toot"


@pytest.fixture
def submit(monkeypatch):
    submit = Mock()
    submit.return_value.json.return_value = {"id": "1", "url": "https://example.org/1"}
    monkeypatch.setattr("toot.api.post_status", submit)
    monkeypatch.setattr("toot.cli.post.save_last_post_id", Mock())
    return submit


def run_post(*args, input=None):
    obj = TootObj(test_ctx=Context(app=None))
    return CliRunner().invoke(post, args, obj=obj, input=input)


def test_recover_editor_draft(draft, submit, monkeypatch):
    monkeypatch.setattr("toot.cli.post.sys", Mock(**{"stdin.isatty.return_value": True}))
    monkeypatch.setattr("toot.utils.subprocess.run", Mock())
    submit.side_effect = ApiError("Too long")
    result = run_post("--editor", "vim", "my draft")

    assert result.exit_code == 1
    assert "Too long" in result.output
    assert str(draft) in result.output
    assert "--editor" in result.output
    assert draft.read_text().startswith("my draft")

    submit.side_effect = None
    result = run_post("--editor", "vim", input="O\n")
    assert result.exit_code == 0
    assert submit.call_args.args[2] == "my draft"
    assert not draft.exists()


def test_unrelated_post_preserves_draft(draft, submit):
    draft.write_text("previous draft")
    submit.side_effect = ApiError("Too long")
    result = run_post("unrelated")
    assert result.exit_code == 1
    assert str(draft) not in result.output

    submit.side_effect = None
    result = run_post("--editor", "vim", input="piped text")
    assert result.exit_code == 0
    assert submit.call_args.args[2] == "piped text"
    assert draft.read_text() == "previous draft"
