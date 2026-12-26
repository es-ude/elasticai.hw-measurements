import json
from logging import Logger, getLogger
from pathlib import Path
from typing import Any

from elasticai.hw_measurements import get_path_to_project
from elasticai.hw_measurements._helper.h5 import settings_to_dict


class JsonHandler:
    _path2file: Path
    _template: dict[str, Any]
    _logger: Logger = getLogger(__name__)

    def __init__(self, template: object, path: Path = Path("config"), file_name: str = "Params") -> None:
        """Creating a class for handling JSON files with settings
        :param template:    Dataclass object or dictionary with the default settings. They are written into the file,
                            if it does not exist yet, and its keys must fit to the ones of the file
        :param path:        Path to the folder of the JSON file (relative paths start in the project folder)
        :param file_name:   Name of the JSON file (with or without the ending .json)
        """
        folder = path if path.is_absolute() else get_path_to_project() / path
        self._path2file = folder / f"{file_name.removesuffix('.json')}.json"
        self._template = settings_to_dict(template)

        if not self._path2file.exists():
            self.write_dict_to_json(self._template)
            self._logger.info(f"Created new JSON file: {self._path2file}")

    @property
    def path2file(self) -> Path:
        """Path to the JSON file"""
        return self._path2file

    def write_dict_to_json(self, config_data: dict[str, Any]) -> None:
        """Writing a dictionary with settings to the JSON file
        :param config_data:     Dictionary with settings
        """
        content = json.dumps(config_data, indent=2)
        self._path2file.parent.mkdir(parents=True, exist_ok=True)
        self._path2file.write_text(content + "\n", encoding="utf-8")

    def get_dict(self) -> dict[str, Any]:
        """Reading the settings from the JSON file
        :return:    Dictionary with settings
        """
        if not self._path2file.exists():
            raise FileNotFoundError(f"JSON file does not exist: {self._path2file}")
        data = json.loads(self._path2file.read_text(encoding="utf-8"))
        self._logger.debug(f"Read JSON file: {self._path2file}")
        return data

    def get_class[Settings](self, class_constructor: type[Settings]) -> Settings:
        """Reading the settings from the JSON file into a class
        :param class_constructor:   Class of the settings
        :return:                    Object of the class with the settings of the file
        """
        data = self.get_dict()
        if missing := self._template.keys() - data.keys():
            raise RuntimeError(
                f"Missing settings {sorted(missing)}, please correct or remove {self._path2file}"
            )
        if unknown := data.keys() - self._template.keys():
            raise RuntimeError(
                f"Unknown settings {sorted(unknown)}, please correct or remove {self._path2file}"
            )
        return class_constructor(**data)
