import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from elasticai.hw_measurements._helper.json import JsonHandler


@dataclass
class SettingsTest:
    path: str
    val: int
    freq: float
    data: list
    meta: dict


settings = SettingsTest(path="Größe", val=1, freq=1e-3, data=[0, 1, 2], meta={"city": "Essen"})
data_wr = {"Name": "John Doe", "Age": 26, "Languages": {"Markup": ["HTML"], "Programming": ["Python"]}}


def test_file_is_created_with_default_settings(tmp_path: Path) -> None:
    hndl = JsonHandler(template=settings, path=tmp_path / "config", file_name="Test")
    assert hndl.path2file == tmp_path / "config" / "Test.json"
    assert hndl.get_class(SettingsTest) == settings


def test_dictionary(tmp_path: Path) -> None:
    assert JsonHandler(template=data_wr, path=tmp_path, file_name="Test").get_dict() == data_wr


def test_ending_of_file_name_is_optional(tmp_path: Path) -> None:
    assert (
        JsonHandler(template=data_wr, path=tmp_path, file_name="Test.json").path2file.name == "Test.json"
    )


def test_existing_file_is_used(tmp_path: Path) -> None:
    hndl = JsonHandler(template=settings, path=tmp_path, file_name="Test")
    hndl.write_dict_to_json(hndl.get_dict() | {"val": 5})
    assert (
        JsonHandler(template=settings, path=tmp_path, file_name="Test").get_class(SettingsTest).val == 5
    )


@pytest.mark.parametrize(
    "change, message", [({"new": 1}, "Unknown.*new"), ({"val": None}, "Missing.*val")]
)
def test_wrong_keys(tmp_path: Path, change: dict, message: str) -> None:
    hndl = JsonHandler(template=settings, path=tmp_path, file_name="Test")
    data = hndl.get_dict() | change
    hndl.path2file.write_text(
        json.dumps({key: value for key, value in data.items() if value is not None})
    )
    with pytest.raises(RuntimeError, match=message):
        hndl.get_class(SettingsTest)


def test_missing_file(tmp_path: Path) -> None:
    hndl = JsonHandler(template=settings, path=tmp_path, file_name="Test")
    hndl.path2file.unlink()
    with pytest.raises(FileNotFoundError):
        hndl.get_dict()
