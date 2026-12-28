"""Release checks on tiny stand-ins, without running the emulator or shipping a disc."""
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import release


@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setattr(release, "ROOT", tmp_path)
    chapters = tmp_path / "work/qa/story/chapters"
    chapters.mkdir(parents=True)
    (chapters / "01_menus.txt").write_text("menu")
    folder = tmp_path / "work/playtest/test/01"
    folder.mkdir(parents=True)
    (folder / "start.txt").write_text("abc a101050\n")
    (folder / "log.tsv").write_text("0000\twait\n0001\tcircle\n")
    for image in ("0000.png", "0001.png"):
        (folder / image).touch()
    (folder / "report.md").write_text("Opened the chart.\nVerdict: PASS\n")
    return folder


def test_only_this_disc_and_all_chapters(session):
    assert release.reports("abc", ["a101050"]) is None
    assert release.reports("xyz", ["a101050"])
    assert release.reports("abc", ["a101050", "b101010"])
    assert release.reports("abc", ["b101010"])


@pytest.mark.parametrize("bad", ["FAIL", "Verdict: BLOCKED", "Verdict: FAIL\nVerdict: PASS",
                                 "- [ ] step 0001 - problem\nVerdict: PASS", ""])
def test_missing_or_failed_verdict(session, bad):
    (session / "report.md").write_text(bad)
    assert release.reports("abc", ["a101050"])


def test_zip(tmp_path, monkeypatch):
    monkeypatch.setattr(release, "ROOT", tmp_path)
    for path in (release.ORIGINAL, release.BUILT, release.ZIP_README):
        (tmp_path / path).parent.mkdir(parents=True)
    (tmp_path / release.ORIGINAL).write_bytes(b"123456789")
    (tmp_path / release.BUILT).write_bytes(b"")
    (tmp_path / release.ZIP_README).write_text("v{VERSION}\n{BASE}\n{PATCHED}")
    patch, archive = tmp_path / "test.xdelta", tmp_path / "test.zip"
    patch.write_bytes(b"patch")
    release.make_zip(patch, archive, "1.0")
    with zipfile.ZipFile(archive) as z:
        assert z.namelist() == ["test.xdelta", "README.md"]
        assert z.read("test.xdelta") == b"patch"
        text = z.read("README.md").decode()
        assert text.startswith("v1.0\n9 bytes, CRC32 CBF43926")
        assert "0 bytes, CRC32 00000000" in text
        assert "{" not in text


def test_locked_zip_keeps_previous_release(tmp_path, monkeypatch):
    old = tmp_path / "test.zip"
    old.write_bytes(b"previous")

    def fake_patch(orig, built, path):
        path.write_bytes(b"new patch")

    def locked(path, target):
        assert target == old
        raise PermissionError("locked archive")

    monkeypatch.setattr(release, "make_patch", fake_patch)
    monkeypatch.setattr(release, "reapply", lambda *_: None)
    monkeypatch.setattr(release, "audit", lambda *_: None)
    monkeypatch.setattr(release, "make_zip", lambda p, z, v: z.write_bytes(b"new zip"))
    monkeypatch.setattr(Path, "replace", locked)
    with pytest.raises(PermissionError):
        release.package(tmp_path, "test", "1.0", "")
    assert list(tmp_path.iterdir()) == [old]
    assert old.read_bytes() == b"previous"
