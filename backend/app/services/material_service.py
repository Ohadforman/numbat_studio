from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from app.config import CUSTOM_MATERIALS_DIR, SEED_MATERIALS_FILE, VENDOR_NUMBAT_BACKEND_DIR
from app.persistence.file_store import FileStore
from app.schemas.materials import MaterialCompareResponse, MaterialCreateRequest, MaterialRecord
from app.utils.ids import make_id, slugify


class MaterialService:
    def __init__(self, store: FileStore) -> None:
        self.store = store
        self.vendor_materials_dir = VENDOR_NUMBAT_BACKEND_DIR / "material_data"

    def _load_native_json(self, path: Path) -> dict[str, Any]:
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"//.*\n", "\n", text)
        return json.loads(text)

    def _extract_matrix(self, raw: dict[str, Any], prefix: str, rows: list[str], cols: list[str]) -> dict[str, Any] | None:
        values = []
        found = False
        for row in rows:
            row_values = []
            for col in cols:
                key = f"{prefix}_{row}{col}"
                if key in raw:
                    found = True
                row_values.append(raw.get(key))
            values.append(row_values)
        if not found:
            return None
        return {"rows": rows, "cols": cols, "values": values}

    def _native_to_record(self, raw: dict[str, Any], *, custom: bool, source_path: Path | None = None) -> MaterialRecord:
        matrix_groups = {
            "stiffness_c": self._extract_matrix(raw, "c", list("123456"), list("123456")),
            "photoelastic_p": self._extract_matrix(raw, "p", list("123456"), list("123456")),
            "viscosity_eta": self._extract_matrix(raw, "eta", list("123456"), list("123456")),
            "piezo_e": self._extract_matrix(raw, "piezo_e", ["x", "y", "z"], list("123456")),
            "piezo_d": self._extract_matrix(raw, "piezo_d", ["x", "y", "z"], list("123456")),
            "piezo_epsS": self._extract_matrix(raw, "piezo_epsS", ["x", "y", "z"], ["x", "y", "z"]),
            "piezo_epsT": self._extract_matrix(raw, "piezo_epsT", ["x", "y", "z"], ["x", "y", "z"]),
        }
        orientations = {key: value for key, value in raw.items() if key.startswith("orientation_")}
        scalar_properties = {
            key: value
            for key, value in raw.items()
            if not key.startswith(("c_", "p_", "eta_", "piezo_", "orientation_")) and not key.startswith("_")
        }
        tags = [
            tag
            for tag in [
                str(raw.get("chemical", "")).lower(),
                str(raw.get("crystal_class", "")).lower(),
                str(raw.get("crystal_sym", "")).lower(),
                "custom" if custom else "official",
            ]
            if tag
        ]
        optical = {
            key: raw[key]
            for key in ("Re_n", "Im_n", "_Re_ne", "_Re_no", "eps_xx_r", "eps_yy_r", "eps_zz_r", "eps_xy_r", "eps_xz_r", "eps_yz_r")
            if key in raw
        }
        mechanics = {key: raw[key] for key in ("s", "EYoung", "nuPoisson", "c_11", "c_12", "c_44") if key in raw}
        return MaterialRecord(
            id=raw["material_name"],
            name=raw["material_name"],
            category=str(raw.get("crystal_class", "material")).lower(),
            tags=sorted(set(tags)),
            source=str(raw.get("doi") or raw.get("institution") or "NumBAT"),
            notes=str(raw.get("comment", "")),
            favorite=raw["material_name"] in {"Vacuum", "SiO2_2016_Smith", "SiO2GeO2_smf28"},
            custom=custom,
            metadata={
                "overview": {
                    "chemical": raw.get("chemical"),
                    "author": raw.get("author"),
                    "date": raw.get("date"),
                    "institution": raw.get("institution"),
                    "format": raw.get("format"),
                    "source_path": str(source_path) if source_path else None,
                },
                "optical": optical,
                "mechanical": mechanics,
                "crystal": {
                    "crystal_class": raw.get("crystal_class"),
                    "crystal_sym": raw.get("crystal_sym"),
                },
                "orientations": orientations,
                "tensors": {key: value for key, value in matrix_groups.items() if value is not None},
                "scalar_properties": scalar_properties,
                "raw_json": raw,
            },
        )

    def _build_native_json(self, payload: MaterialCreateRequest, material_id: str | None = None) -> dict[str, Any]:
        metadata = payload.metadata
        raw_json = metadata.get("raw_json")
        if isinstance(raw_json, dict):
            raw = dict(raw_json)
        else:
            raw = {}
        overview = metadata.get("overview", {}) if isinstance(metadata.get("overview"), dict) else {}
        optical = metadata.get("optical", {}) if isinstance(metadata.get("optical"), dict) else {}
        mechanical = metadata.get("mechanical", {}) if isinstance(metadata.get("mechanical"), dict) else {}
        crystal = metadata.get("crystal", {}) if isinstance(metadata.get("crystal"), dict) else {}
        orientations = metadata.get("orientations", {}) if isinstance(metadata.get("orientations"), dict) else {}
        scalar_properties = metadata.get("scalar_properties", {}) if isinstance(metadata.get("scalar_properties"), dict) else {}
        tensors = metadata.get("tensors", {}) if isinstance(metadata.get("tensors"), dict) else {}

        raw.setdefault("material_name", material_id or payload.name)
        raw.setdefault("format", "NumBATMaterial-fmt-2.0")
        raw.setdefault("chemical", overview.get("chemical") or payload.category)
        raw.setdefault("author", overview.get("author") or "NumBAT Studio")
        raw.setdefault("date", overview.get("date") or "2026-04-14")
        raw.setdefault("institution", overview.get("institution") or "Local workspace")
        raw.setdefault("doi", payload.source or overview.get("doi") or "local-custom")
        raw["comment"] = payload.notes or raw.get("comment", "")

        for section in (optical, mechanical, crystal, orientations, scalar_properties):
            for key, value in section.items():
                raw[key] = value

        for tensor_name, tensor in tensors.items():
            if not isinstance(tensor, dict):
                continue
            rows = tensor.get("rows", [])
            cols = tensor.get("cols", [])
            values = tensor.get("values", [])
            prefix_map = {
                "stiffness_c": "c",
                "photoelastic_p": "p",
                "viscosity_eta": "eta",
                "piezo_e": "piezo_e",
                "piezo_d": "piezo_d",
                "piezo_epsS": "piezo_epsS",
                "piezo_epsT": "piezo_epsT",
            }
            prefix = prefix_map.get(tensor_name)
            if not prefix:
                continue
            for row_index, row_key in enumerate(rows):
                for col_index, col_key in enumerate(cols):
                    value = values[row_index][col_index]
                    if value not in (None, ""):
                        raw[f"{prefix}_{row_key}{col_key}"] = value

        raw.setdefault("Re_n", 1.0)
        raw.setdefault("Im_n", 0.0)
        return raw

    def list_materials(self) -> list[MaterialRecord]:
        records: list[MaterialRecord] = []
        for path in sorted(self.vendor_materials_dir.glob("*.json")):
            records.append(self._native_to_record(self._load_native_json(path), custom=False, source_path=path))
        seed_payload = self.store.read_json(SEED_MATERIALS_FILE, default=[])
        records.extend(MaterialRecord(**item) for item in seed_payload)
        for path in sorted(CUSTOM_MATERIALS_DIR.glob("*.json")):
            payload = self.store.read_json(path, default={})
            if "material_name" in payload:
                records.append(self._native_to_record(payload, custom=True, source_path=path))
            else:
                records.append(MaterialRecord(**payload))
        deduped = {item.id: item for item in records}
        return sorted(deduped.values(), key=lambda item: (not item.favorite, item.name.lower()))

    def get_material(self, material_id: str) -> MaterialRecord:
        for material in self.list_materials():
            if material.id == material_id:
                return material
        raise FileNotFoundError(f"Material '{material_id}' was not found.")

    def save_material(self, payload: MaterialCreateRequest, material_id: str | None = None) -> MaterialRecord:
        raw = self._build_native_json(payload, material_id=material_id or payload.name)
        target = CUSTOM_MATERIALS_DIR / f"{slugify(raw['material_name'])}.json"
        vendor_target = self.vendor_materials_dir / f"{slugify(raw['material_name'])}.json"
        self.store.write_json(target, raw)
        self.store.write_json(vendor_target, raw)
        return self._native_to_record(raw, custom=True, source_path=target)

    def duplicate_material(self, material_id: str) -> MaterialRecord:
        existing = self.get_material(material_id)
        request = MaterialCreateRequest(
            name=f"{existing.name} Copy",
            category=existing.category,
            tags=existing.tags,
            source=existing.source,
            notes=existing.notes,
            favorite=existing.favorite,
            metadata=existing.metadata,
        )
        return self.save_material(request)

    def compare_materials(self, material_ids: list[str]) -> MaterialCompareResponse:
        materials = [self.get_material(material_id) for material_id in material_ids]
        key_sets = [set(material.metadata.keys()) for material in materials]
        shared = sorted(set.intersection(*key_sets)) if key_sets else []
        differing = sorted(set.union(*key_sets) - set(shared)) if key_sets else []
        return MaterialCompareResponse(materials=materials, shared_keys=shared, differing_keys=differing)
