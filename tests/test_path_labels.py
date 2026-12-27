"""Filesystem paths serialize as their exact caller-supplied string."""
import io
import json
import os
from pathlib import Path

import pytest
from PIL import Image
from blindsight import extract
from blindsight.extractor import SelectionError
from blindsight.mcp_server import _extract_from_source


class PathLabel(os.PathLike):
    def __init__(self, value, another=None):
        self.value, self.another = value, another
        self.calls = 0

    def __fspath__(self):
        self.calls += 1
        return self.another if self.calls > 1 and self.another is not None else self.value

    def __str__(self):
        return "not the opened path"


class MisleadingString(str):
    def __str__(self):
        return "not the opened path"


def test_str_pathlike_exact_serialization(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    folder=Path("images");folder.mkdir()
    path=folder/"é 雪 [quote'].png"
    Image.new("RGB",(16,12),(10,40,70)).save(path)
    alias=folder/"alias.png";alias.symlink_to(path.name)
    cases=[str(path),path,path.absolute(),alias,
           "./images//é 雪 [quote'].png",
           PathLabel("./images//é 雪 [quote'].png"),
           PathLabel(MisleadingString("./images//é 雪 [quote'].png")),
           MisleadingString("./images//é 雪 [quote'].png")]
    for value in cases:
        label=value.value if isinstance(value,PathLabel) else os.fspath(value)
        label=str.__str__(label)
        expected=extract(label,modules=["stats","colors"])
        observed=extract(value,modules=["stats","colors"])
        assert type(observed.source) is str and observed.source==label
        assert json.loads(json.dumps(observed.to_json(),ensure_ascii=False))==expected.to_json()
        assert observed.to_text()==expected.to_text()
        if isinstance(value,PathLabel):assert value.calls==1


def test_pathlike_selected_tiff_uses_one_path_for_identity_and_bytes(tmp_path):
    path=tmp_path/"pages.tif";another=tmp_path/"different.tif"
    first=Image.new("L",(16,12),30)
    first.save(path,save_all=True,append_images=[Image.new("L",(20,16),90)])
    first.save(another,save_all=True,append_images=[Image.new("L",(20,16),240)])
    source=PathLabel(str(path),str(another))
    d=extract(source,page_index=1,modules=["stats"])
    ref=extract(str(path),page_index=1,modules=["stats"])
    assert source.calls==1
    assert json.loads(json.dumps(d.to_json()))==ref.to_json()
    assert d.to_text()==ref.to_text()
    assert d.source_page["ifd_index"]==1


@pytest.mark.parametrize("kind",["bytes","byte-backed","filelike","invalid","arbitrary"])
def test_unsupported_path_objects_are_not_silently_rewritten(tmp_path,kind):
    path=tmp_path/"x.png";Image.new("RGB",(8,8)).save(path)
    value={"bytes":os.fsencode(path),"byte-backed":PathLabel(os.fsencode(path)),
           "filelike":io.BytesIO(path.read_bytes()),"invalid":PathLabel(42),"arbitrary":42}[kind]
    with pytest.raises(TypeError):
        extract(value,modules=["stats"])
    if isinstance(value,PathLabel):assert value.calls==1


def test_path_conversion_error_and_validation_order():
    class Broken(os.PathLike):
        calls=0
        def __fspath__(self):
            self.calls+=1
            raise RuntimeError("path error")
    value=Broken()
    with pytest.raises(SelectionError):extract(value,frame_index=-1)
    assert value.calls==0
    with pytest.raises(RuntimeError,match="path error"):extract(value,modules=["stats"])
    assert value.calls==1


def test_mcp_string_crop_scope_unchanged(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    folder=Path("images");folder.mkdir()
    Image.new("RGB",(16,12),(3,5,11)).save(folder/"x.png")
    d=_extract_from_source("./images//x.png",modules=["stats"],crop=(.1,.1,.9,.9))
    assert d.source.startswith("./images//x.png [region ")
    assert json.loads(json.dumps(d.to_json()))==d.to_json()
    assert d.region["box_pixels"]==[2,1,14,11]
