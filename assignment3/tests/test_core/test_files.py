from deck_generator.core import write_json


def test_write_json_uses_unix_line_endings(tmp_path):
    write_json(tmp_path / "a.json", {"a": 1})
    assert b"\r" not in (tmp_path / "a.json").read_bytes()
