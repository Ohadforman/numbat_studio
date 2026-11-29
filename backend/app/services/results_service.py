from __future__ import annotations

from pathlib import Path

from app.persistence.file_store import FileStore


class ResultsService:
    def __init__(self, store: FileStore) -> None:
        self.store = store

    def _collect_artifacts(self, output_dir: Path) -> list[dict]:
        artifacts: list[dict] = []
        supported_ext = {".png", ".pdf", ".csv", ".txt", ".npz"}
        for path in sorted(output_dir.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in supported_ext:
                continue
            relative = path.relative_to(output_dir)
            suffix = path.suffix.lower()
            kind = {
                ".png": "image",
                ".pdf": "document",
                ".csv": "table",
                ".txt": "table",
                ".npz": "binary",
            }.get(suffix, "file")
            group = relative.parts[0] if len(relative.parts) > 1 else "root"
            artifacts.append(
                {
                    "name": path.name,
                    "path": relative.as_posix(),
                    "kind": kind,
                    "group": group,
                }
            )
        return artifacts

    def load_result(self, path: Path, run_id: str | None = None, output_dir: Path | None = None) -> dict:
        payload = self.store.read_json(path, default=None)
        if not payload:
            raise FileNotFoundError(f"Result file '{path}' was not found.")
        scanned_artifacts = self._collect_artifacts(output_dir) if output_dir and output_dir.exists() else []
        payload_artifacts = payload.get("artifacts")
        if not isinstance(payload_artifacts, list) or not payload_artifacts:
            payload["artifacts"] = scanned_artifacts
        elif scanned_artifacts:
            seen_paths = {
                artifact.get("path")
                for artifact in payload_artifacts
                if isinstance(artifact, dict)
            }
            payload["artifacts"] = payload_artifacts + [
                artifact for artifact in scanned_artifacts if artifact.get("path") not in seen_paths
            ]
        if run_id and isinstance(payload.get("artifacts"), list):
            payload["artifacts"] = [
                {
                    **artifact,
                    "url": f"/api/results/{run_id}/artifacts/{artifact['path']}",
                }
                for artifact in payload["artifacts"]
                if isinstance(artifact, dict) and artifact.get("path")
            ]
        return payload

    def compare(self, result_payloads: list[dict]) -> dict:
        return {
            "runs": [
                {
                    "run_id": item.get("run_id"),
                    "peak_gain_db": item.get("summary", {}).get("peak_gain_db"),
                    "dominant_acoustic_frequency_ghz": item.get("summary", {}).get("dominant_acoustic_frequency_ghz"),
                }
                for item in result_payloads
            ]
        }
