import json
from dataclasses import asdict, is_dataclass
from pathlib import Path
from types import TracebackType
from typing import Any, Self

import h5py
import numpy as np

FILE_SUFFIX = ".h5"
_ATTR_SETTINGS = "settings"
_ATTR_LIST = "list_of_arrays"


def settings_to_dict(settings: object) -> dict[str, Any]:
    """Converting a settings object (dataclass, dictionary or plain class) into a dictionary
    :param settings:    Object with the settings of the measurement
    :return:            Dictionary with all public, non-callable attributes
    """
    if isinstance(settings, dict):
        return dict(settings)
    if is_dataclass(settings) and not isinstance(settings, type):
        return asdict(settings)
    return {
        name: getattr(settings, name)
        for name in dir(settings)
        if not name.startswith("_") and not callable(getattr(settings, name))
    }


def _is_ragged(data: Any) -> bool:
    """True for a list/tuple of arrays with different shapes, which cannot be stacked into one array"""
    if not isinstance(data, (list, tuple)):
        return False
    try:
        np.asarray(data)
    except ValueError:
        return True
    return False


def _read_item(item: Any) -> Any:
    if isinstance(item, h5py.Group):
        return [np.asarray(item[name][()]) for name in sorted(item.keys())]
    return item[()]


def _json_default(value: Any) -> Any:
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    return str(value)


class MeasurementWriter:
    """Writing the results of a measurement continuously into a HDF5 file.

    The file is created at the start of the measurement. Each dataset is created with its final
    size and filled value by value, and every write is flushed to the disk. If the measurement
    is aborted, everything measured until then is in the file.

    Usage:
        with MeasurementWriter(path=Path("runs/test.h5"), settings=settings) as writer:
            writer.write_array("stim", stimuli)
            writer.create_dataset("ch00", shape=(num_rpt, num_steps, num_ovr))
            writer.write("ch00", (rpt_idx, step_idx), values)
    """

    def __init__(self, path: Path, settings: object | None = None) -> None:
        """Creating the file (an existing file with the same name will be overwritten)
        :param path:        Path to the HDF5 file (the suffix '.h5' is added if missing)
        :param settings:    Object with the settings of the measurement, stored as JSON in the file attributes
        """
        path = Path(path)
        self._path = path if path.suffix in (FILE_SUFFIX, ".hdf5") else path.with_suffix(FILE_SUFFIX)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._file = h5py.File(self._path, "w")
        if settings is not None:
            self._file.attrs[_ATTR_SETTINGS] = json.dumps(
                settings_to_dict(settings), default=_json_default
            )
            self._file.flush()

    @property
    def path(self) -> Path:
        return self._path

    def write_array(self, name: str, data: Any) -> None:
        """Writing a complete array (e.g. the stimulation) as new dataset
        :param name:    Name of the dataset
        :param data:    Array-like data (scalars are also possible). A list of arrays with different shapes
                        (e.g. one waveform per frequency) is stored as group and returned as list of arrays
        """
        if _is_ragged(data):
            group = self._file.create_group(name)
            group.attrs[_ATTR_LIST] = True
            for idx, item in enumerate(data):
                group.create_dataset(f"{idx:06d}", data=np.asarray(item))
        else:
            self._file.create_dataset(name, data=np.asarray(data))
        self._file.flush()

    def create_dataset(self, name: str, shape: tuple[int, ...], dtype: Any = float) -> None:
        """Creating a dataset with its final size, which is filled by write(), initialized with zero
        :param name:    Name of the dataset
        :param shape:   Final shape of the dataset
        :param dtype:   Data type of the dataset
        """
        self._file.create_dataset(name, shape=shape, dtype=dtype, fillvalue=0)
        self._file.flush()

    def write(self, name: str, index: Any, values: Any) -> None:
        """Writing values into a part of an existing dataset and flushing it to the disk
        :param name:    Name of the dataset created with create_dataset()
        :param index:   Index (or slice) of the part like in numpy, e.g. (rpt_idx, step_idx)
        :param values:  Values to write
        """
        self._file[name][index] = values
        self._file.flush()

    def link(self, name: str, target: str) -> None:
        """Adding a further name for an existing dataset (a hard link, no data is copied)
        :param name:    New name
        :param target:  Name of the existing dataset
        """
        self._file[name] = self._file[target]
        self._file.flush()

    def flush(self) -> None:
        self._file.flush()

    def close(self) -> None:
        if self._file:
            self._file.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()


def save_measurement(path: Path, data: dict, settings: object | None = None) -> Path:
    """Writing a complete measurement (all data in memory) into a HDF5 file
    :param path:        Path to the HDF5 file
    :param data:        Dictionary with arrays (or scalars)
    :param settings:    Object with the settings of the measurement
    :return:            Path to the written file
    """
    with MeasurementWriter(path=path, settings=settings) as writer:
        for name, values in data.items():
            writer.write_array(name, values)
    return writer.path


def read_measurement(path: Path, load_settings: bool = False) -> tuple[dict, dict]:
    """Reading a HDF5 file written by MeasurementWriter
    :param path:            Path to the HDF5 file
    :param load_settings:   If True, the settings are returned in the second dictionary
    :return:                Tuple of (data dictionary with numpy arrays (lists of arrays for ragged data), settings dictionary)
    """
    with h5py.File(path, "r") as file:
        data = {name: _read_item(item) for name, item in file.items()}
        raw = file.attrs.get(_ATTR_SETTINGS)
    settings = json.loads(raw) if load_settings and raw is not None else {}
    return data, settings
