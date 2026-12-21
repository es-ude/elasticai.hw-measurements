from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pytest

from .h5 import MeasurementWriter, read_measurement, save_measurement, settings_to_dict


@dataclass
class SettingsDummy:
    system_id: str = "7"
    num_rpt: int = 2
    chnl: list = field(default_factory=lambda: [0, 1])
    rang: np.ndarray = field(default_factory=lambda: np.array([0.0, 5.0]))


class SettingsPlain:
    lr = 0.01
    batch_size = 32

    def method(self) -> None:
        pass


def test_settings_to_dict_from_dataclass() -> None:
    assert settings_to_dict(SettingsDummy())["system_id"] == "7"


def test_settings_to_dict_from_plain_class_without_methods() -> None:
    assert settings_to_dict(SettingsPlain()) == {"lr": 0.01, "batch_size": 32}


def test_writer_adds_suffix_and_creates_folder(tmp_path: Path) -> None:
    with MeasurementWriter(path=tmp_path / "sub" / "run") as writer:
        pass
    assert writer.path == tmp_path / "sub" / "run.h5"
    assert writer.path.exists()


def test_writer_writes_arrays_and_part_of_dataset(tmp_path: Path) -> None:
    with MeasurementWriter(path=tmp_path / "run.h5") as writer:
        writer.write_array("stim", np.arange(3.0))
        writer.create_dataset("ch00", shape=(2, 3, 4))
        writer.write("ch00", (1, 2), np.array([1.0, 2.0, 3.0, 4.0]))

    data, settings = read_measurement(tmp_path / "run.h5")
    np.testing.assert_array_equal(data["stim"], np.arange(3.0))
    assert data["ch00"].shape == (2, 3, 4)
    np.testing.assert_array_equal(data["ch00"][1, 2], [1.0, 2.0, 3.0, 4.0])
    assert data["ch00"].sum() == 10.0
    assert settings == {}


def test_values_are_in_file_after_abort_of_measurement(tmp_path: Path) -> None:
    with pytest.raises(KeyboardInterrupt):
        with MeasurementWriter(path=tmp_path / "run.h5", settings=SettingsDummy()) as writer:
            writer.create_dataset("ch00", shape=(1, 5, 1))
            for idx in range(5):
                if idx == 3:
                    raise KeyboardInterrupt
                writer.write("ch00", (0, idx), [idx + 1.0])

    data, settings = read_measurement(tmp_path / "run.h5", load_settings=True)
    np.testing.assert_array_equal(data["ch00"][0, :, 0], [1.0, 2.0, 3.0, 0.0, 0.0])
    assert settings["system_id"] == "7"


def test_settings_are_loaded_only_on_request(tmp_path: Path) -> None:
    with MeasurementWriter(path=tmp_path / "run.h5", settings=SettingsDummy()):
        pass
    assert read_measurement(tmp_path / "run.h5", load_settings=False)[1] == {}
    settings = read_measurement(tmp_path / "run.h5", load_settings=True)[1]
    assert settings == {"system_id": "7", "num_rpt": 2, "chnl": [0, 1], "rang": [0.0, 5.0]}


def test_link_is_the_same_dataset_without_copy(tmp_path: Path) -> None:
    with MeasurementWriter(path=tmp_path / "run.h5") as writer:
        writer.create_dataset("rpt00", shape=(2, 2))
        writer.link("rpt01", "rpt00")
        writer.write("rpt00", (1, 1), 3.0)

    data, _ = read_measurement(tmp_path / "run.h5")
    np.testing.assert_array_equal(data["rpt00"], data["rpt01"])
    assert data["rpt01"][1, 1] == 3.0


def test_existing_file_is_overwritten(tmp_path: Path) -> None:
    save_measurement(tmp_path / "run.h5", {"a": np.ones(3)})
    save_measurement(tmp_path / "run.h5", {"b": np.zeros(2)})
    data, _ = read_measurement(tmp_path / "run.h5")
    assert list(data) == ["b"]


def test_save_measurement_with_scalar(tmp_path: Path) -> None:
    path = save_measurement(tmp_path / "run", {"a": np.array([1, 2, 3]), "b": 5})
    data, _ = read_measurement(path)
    assert path.name == "run.h5"
    assert data["b"] == 5
    np.testing.assert_array_equal(data["a"], [1, 2, 3])


def test_list_of_arrays_with_different_shapes_is_stored_as_list(tmp_path: Path) -> None:
    data = {
        "f_sig": np.array([1.0, 2.0, 3.0]),
        "data_in": [np.arange(4.0), np.arange(7.0), np.arange(2.0)],
        "process_time": [10, 20, 30],
    }
    path = save_measurement(tmp_path / "ragged.h5", data)

    loaded, _ = read_measurement(path)
    assert isinstance(loaded["data_in"], list)
    assert len(loaded["data_in"]) == 3
    for stored, check in zip(loaded["data_in"], data["data_in"]):
        np.testing.assert_array_equal(stored, check)
    np.testing.assert_array_equal(loaded["process_time"], [10, 20, 30])
    np.testing.assert_array_equal(loaded["f_sig"], data["f_sig"])


def test_list_of_arrays_with_equal_shapes_is_stored_as_array(tmp_path: Path) -> None:
    data = {"data_out": [np.arange(4.0), np.arange(4.0) + 10]}
    path = save_measurement(tmp_path / "equal.h5", data)

    loaded, _ = read_measurement(path)
    assert loaded["data_out"].shape == (2, 4)
