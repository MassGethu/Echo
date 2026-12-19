"""Canonical labels: spelling, synonyms, taxonomy, and which source wins."""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from pathlib import PurePosixPath
from typing import Callable, Iterable

from canopy.common import Config, ConfigError

from .tables import column_name, read_frame
from .values import text


def label_key(label: str) -> str:
    """Form used to compare labels: case, spaces, underscores and hyphens do not matter."""
    return " ".join(re.sub(r"[_\-\s]+", " ", label).split()).casefold()


class Labeller:
    """Map raw labels to canonical ones.

    Order: synonyms, then taxonomy (common to scientific name), then the spelling
    used in the config, then the most frequent spelling in the data.
    """

    def __init__(self, cfg: Config, raw_labels: Iterable[str], warn: Callable[[str], None]):
        labels, split = cfg["labels"], cfg["split"]
        self.synonyms = {label_key(str(k)): str(v) for k, v in (labels["synonyms"] or {}).items()}
        self.taxonomy = self._read_taxonomy(cfg, warn)
        listed = [*labels["noise_labels"], *labels["ignore_labels"]]
        for key in ("holdout_val_species", "holdout_test_species"):
            listed += split[key] if isinstance(split[key], list) else []
        self.spelling = {label_key(str(s)): str(s) for s in listed}
        counts = Counter(t for raw in raw_labels if (t := text(raw)))
        for spelling, _ in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
            self.spelling.setdefault(label_key(spelling), spelling)
        self.noise = {self.canonical(str(s)) for s in labels["noise_labels"]}

    @staticmethod
    def _read_taxonomy(cfg: Config, warn: Callable[[str], None]) -> dict[str, str]:
        spec = cfg["taxonomy"]
        if not spec or not spec["path"]:
            return {}
        frame = read_frame(cfg.root / spec["path"], warn)
        columns = {k: column_name(v) for k, v in spec["columns"].items() if v}
        absent = sorted(set(columns.values()) - set(frame.columns))
        if absent or "species" not in columns:
            raise ConfigError(f"taxonomy: needs a 'species' column; missing {absent}, has {sorted(frame.columns)}")
        species = [text(v) for v in frame[columns["species"]]]
        names = {label_key(s): s for s in species if s}
        if "common" in columns:
            shared = defaultdict(set)
            for s, common in zip(species, frame[columns["common"]]):
                if s and text(common):
                    shared[label_key(text(common))].add(s)
            unclear = sorted(k for k, v in shared.items() if len(v) > 1)
            if unclear:
                warn(f"taxonomy: common name(s) shared by several species are not translated: {unclear[:5]}")
            for key, options in shared.items():
                if len(options) == 1:
                    names.setdefault(key, next(iter(options)))
        return names

    def canonical(self, raw: str | None) -> str | None:
        """Canonical label, or None when there is none."""
        cleaned = text(raw)
        if cleaned is None:
            return None
        cleaned = self.synonyms.get(label_key(cleaned), cleaned)
        key = label_key(cleaned)
        return self.taxonomy.get(key) or self.spelling.get(key, cleaned)

    def resolve(self, table_labels: list[str], path_label: str | None, path_source: str) -> dict:
        """Label columns for one observation. A table label beats a path label."""
        options = [(raw, self.canonical(raw), "table") for raw in table_labels]
        options.append((path_label, self.canonical(path_label), path_source))
        usable = [o for o in options if o[1] is not None]
        raw, label, source = usable[0] if usable else (options[0][0], None, "none")
        return {"label_raw": raw, "label": label, "label_source": source,
                "label_conflict": len({o[1] for o in usable}) > 1,
                "is_noise_label": None if label is None else label in self.noise}


def path_labeller(cfg: Config) -> tuple[Callable[[str], str | None], str]:
    """Function giving the label found in a file's path, and its ``label_source``."""
    mode, pattern = cfg["files"]["label_from"], cfg["files"]["label_regex"]
    if mode == "folder":
        return lambda rel: PurePosixPath(rel).parent.name or None, "folder"
    if mode == "filename_regex":
        try:
            regex = re.compile(pattern or "")
        except re.error as error:
            raise ConfigError(f"files.label_regex is not valid: {error}") from error
        if not regex.groups:
            raise ConfigError("files.label_regex needs a group, e.g. '^(?P<label>[a-z]+)_'")
        group = "label" if "label" in regex.groupindex else 1

        def from_name(rel: str) -> str | None:
            found = regex.search(PurePosixPath(rel).name)
            return found[group] if found else None

        return from_name, "filename"
    return lambda rel: None, "none"
