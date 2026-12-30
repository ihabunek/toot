from unittest.mock import Mock

import pytest
from click.testing import CliRunner

from toot import User
from toot.cli import Context, TootObj
from toot.cli.post import post
from toot.exceptions import ApiError


@pytest.fixture
def reply(monkeypatch):
    user = User("home.test", "me", "token")
    obj = TootObj(test_ctx=Context(app=None, user=user))
    fetch = Mock()
    fetch.return_value.json.return_value = {
        "account": {"acct": "alice@remote.test"},
        "mentions": [{"acct": name} for name in ["me", "bob", "alice@remote.test", "me@remote.test"]],
    }
    submit = Mock()
    submit.return_value.json.return_value = {"id": "99", "url": "https://home.test/99"}
    monkeypatch.setattr("toot.api.fetch_status", fetch)
    monkeypatch.setattr("toot.api.post_status", submit)
    monkeypatch.setattr("toot.cli.post.save_last_post_id", Mock())
    return obj, fetch, submit


@pytest.mark.parametrize("args, text, expected", [
    (["-r", "42"], "Hi", "Hi"),
    (["--mention-all"], "Hi", "Hi"),
    (["-r", "42", "--mention-author"], "Hi", "@alice@remote.test Hi"),
    (["-r", "42", "--mention-all"], "Hi", "@alice@remote.test @bob @me@remote.test Hi"),
    (["-r", "42", "--mention-all"], "@BOB@home.test, hi @Alice@remote.test!",
     "@me@remote.test @BOB@home.test, hi @Alice@remote.test!"),
    (["-r", "42", "--mention-all"], "Hi @bob@remote.test",
     "@alice@remote.test @bob @me@remote.test Hi @bob@remote.test"),
])
def test_reply_mentions(reply, args, text, expected):
    obj, fetch, submit = reply

    result = CliRunner().invoke(post, [*args, text], obj=obj)

    assert result.exit_code == 0, result.output
    assert submit.call_args.args[2] == expected
    assert submit.call_args.kwargs["in_reply_to_id"] == ("42" if "-r" in args else None)
    if "-r" in args and ("--mention-all" in args or "--mention-author" in args):
        fetch.assert_called_once_with(None, obj.test_ctx.user, "42")
    else:
        fetch.assert_not_called()


def test_reply_to_boost(reply):
    obj, fetch, submit = reply
    fetch.return_value.json.return_value = {
        "account": {"acct": "booster"},
        "reblog": {"id": "7", "account": {"acct": "author"}},
    }
    result = CliRunner().invoke(post, ["-r", "42", "--mention-author"], obj=obj, input="Hi")
    assert result.exit_code == 0, result.output
    assert submit.call_args.args[2] == "@author Hi"
    assert submit.call_args.kwargs["in_reply_to_id"] == "7"


def test_reply_last_skips_own_account(reply, monkeypatch):
    obj, fetch, submit = reply
    fetch.return_value.json.return_value = {"account": {"acct": "me"}}
    monkeypatch.setattr("toot.cli.post.get_last_post_id", Mock(return_value="42"))
    result = CliRunner().invoke(post, ["--reply-last", "--mention-author", "Hi"], obj=obj)
    assert result.exit_code == 0, result.output
    assert submit.call_args.args[2] == "Hi"
    assert submit.call_args.kwargs["in_reply_to_id"] == "42"


def test_failed_parent_lookup_skips_upload_and_editor(reply, monkeypatch):
    obj, fetch, submit = reply
    fetch.side_effect = ApiError("Parent unavailable")
    upload = Mock(return_value=[])
    editor = Mock(return_value="my draft")
    monkeypatch.setattr("toot.cli.post._upload_media", upload)
    monkeypatch.setattr("toot.cli.post.sys", Mock(**{"stdin.isatty.return_value": True}))
    monkeypatch.setattr("toot.cli.post.editor_input", editor)

    result = CliRunner().invoke(
        post, ["-r", "42", "--mention-author", "--editor", "vim", "my draft"], obj=obj
    )
    assert result.exit_code == 1
    assert "Parent unavailable" in result.output
    upload.assert_not_called()
    editor.assert_not_called()
    submit.assert_not_called()


def test_mention_all_without_mentions_field(reply):
    obj, fetch, submit = reply
    fetch.return_value.json.return_value = {"account": {"acct": "author"}}
    result = CliRunner().invoke(post, ["-r", "42", "--mention-all", "Hi"], obj=obj)
    assert result.exit_code == 0, result.output
    assert submit.call_args.args[2] == "@author Hi"
