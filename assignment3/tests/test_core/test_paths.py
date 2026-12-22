import pytest

from deck_generator.core import PathError, resolve_build_paths, resolve_inside, validate_output_name


@pytest.mark.parametrize("relative", ["../outside.json", "/tmp/x.json", "C:/x.json", "a\\b.json", "", "a/../../b"])
def test_resolve_inside_rejects_escape(tmp_path, relative):
    with pytest.raises(PathError):
        resolve_inside(tmp_path, relative)


def test_resolve_inside_accepts_child(tmp_path):
    assert resolve_inside(tmp_path, "runs/a.json") == (tmp_path / "runs" / "a.json").resolve()


def test_resolve_inside_rejects_root_itself(tmp_path):
    with pytest.raises(PathError, match="Outside workspace"):
        resolve_inside(tmp_path, ".")


def test_resolve_inside_rejects_symlink_escape(tmp_path):
    home = tmp_path / "base"
    home.mkdir()
    try:
        (home / "link").symlink_to(tmp_path, target_is_directory=True)
    except OSError:
        pytest.skip("OS does not allow test symlinks")
    with pytest.raises(PathError, match="Outside"):
        resolve_inside(home, "link/output.pptx")


@pytest.mark.parametrize("name", ["../escape.pptx", "C:\\escape.pptx", "/tmp/escape.pptx", "dir/escape.pptx",
                                  "bad.pdf", ".hidden.pptx"])
def test_validate_output_name_rejects_unsafe(name):
    with pytest.raises(PathError, match="Unsafe output name"):
        validate_output_name(name)


def test_resolve_build_paths_refuses_overwrite(tmp_path):
    (tmp_path / "outline.json").write_text("{}", encoding="utf-8")
    (tmp_path / "deck.pptx").write_bytes(b"x")
    with pytest.raises(PathError, match="overwrite"):
        resolve_build_paths(tmp_path, "outline.json", "deck.pptx")


def test_resolve_build_paths_requires_json_spec(tmp_path):
    (tmp_path / "outline.txt").write_text("{}", encoding="utf-8")
    with pytest.raises(PathError, match="JSON spec"):
        resolve_build_paths(tmp_path, "outline.txt", "deck.pptx")
