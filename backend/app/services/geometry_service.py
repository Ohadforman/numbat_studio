from __future__ import annotations

from app.schemas.geometry import FiberGeometry, GeometryPreset, GeometryValidationResponse


class GeometryService:
    def validate(self, geometry: FiberGeometry) -> GeometryValidationResponse:
        warnings: list[str] = []
        previous = 0.0
        summary_rows = []
        annotations = []
        for index, layer in enumerate(geometry.layers):
            if layer.radius_um <= previous:
                warnings.append(f"Layer '{layer.name}' must be larger than the previous layer.")
            thickness = layer.radius_um - previous
            if thickness < 0.05:
                warnings.append(f"Layer '{layer.name}' is extremely thin ({thickness:.4f} um); meshing may become unstable.")
            summary_rows.append(
                {
                    "index": index + 1,
                    "name": layer.name,
                    "material_id": layer.material_id,
                    "radius_um": layer.radius_um,
                    "thickness_um": round(thickness, 4),
                }
            )
            annotations.append(
                {
                    "label": f"{layer.name}: {layer.radius_um:.2f} um",
                    "radius_um": layer.radius_um,
                }
            )
            previous = layer.radius_um
        outer_radius = geometry.layers[-1].radius_um
        if outer_radius < 5:
            warnings.append("Outer radius is very small; check that units are in microns.")
        if len(geometry.layers) > 12:
            warnings.append("Large multilayer stack detected; expect heavier meshing and longer solve times.")
        return GeometryValidationResponse(
            is_valid=not warnings,
            warnings=warnings,
            summary_rows=summary_rows,
            outer_radius_um=outer_radius,
            annotations=annotations,
        )

    def presets(self) -> list[GeometryPreset]:
        return [
            GeometryPreset(
                id="silica_nanowire",
                label="Silica Nanowire",
                description="Minimal air-clad circular fiber for tight optical confinement studies.",
                geometry=FiberGeometry(
                    name="Silica Nanowire",
                    layers=[
                        {
                            "id": "core",
                            "name": "Core",
                            "material_id": "silica_fused",
                            "radius_um": 0.4,
                            "color": "#60a5fa",
                        },
                        {
                            "id": "air",
                            "name": "Air Surround",
                            "material_id": "air",
                            "radius_um": 6.0,
                            "color": "#111827",
                        },
                    ],
                ),
            ),
            GeometryPreset(
                id="standard_core_cladding",
                label="Standard Core / Cladding",
                description="Step-index telecom style circular fiber with Ge-doped core.",
                geometry=FiberGeometry(
                    name="Standard Fiber",
                    layers=[
                        {
                            "id": "core",
                            "name": "Core",
                            "material_id": "germania_doped_silica",
                            "radius_um": 4.1,
                            "color": "#38bdf8",
                        },
                        {
                            "id": "cladding",
                            "name": "Cladding",
                            "material_id": "silica_fused",
                            "radius_um": 62.5,
                            "color": "#818cf8",
                        },
                    ],
                ),
            ),
            GeometryPreset(
                id="multilayer_fiber",
                label="Multilayer Circular Fiber",
                description="Three-layer concentric design for SBS or coating studies.",
                geometry=FiberGeometry(
                    name="Multilayer Circular Fiber",
                    layers=[
                        {
                            "id": "core",
                            "name": "Core",
                            "material_id": "germania_doped_silica",
                            "radius_um": 5.0,
                            "color": "#38bdf8",
                        },
                        {
                            "id": "inner_cladding",
                            "name": "Inner Cladding",
                            "material_id": "silica_fused",
                            "radius_um": 40.0,
                            "color": "#7c3aed",
                        },
                        {
                            "id": "outer_cladding",
                            "name": "Outer Cladding",
                            "material_id": "fluorine_doped_silica",
                            "radius_um": 62.5,
                            "color": "#f59e0b",
                        },
                    ],
                ),
            ),
            GeometryPreset(
                id="w_fiber",
                label="W-Fiber",
                description="High-index core with a depressed trench before the outer cladding.",
                geometry=FiberGeometry(
                    name="W-Fiber",
                    layers=[
                        {
                            "id": "core",
                            "name": "Core",
                            "material_id": "germania_doped_silica",
                            "radius_um": 4.3,
                            "color": "#38bdf8",
                        },
                        {
                            "id": "trench",
                            "name": "Depressed Trench",
                            "material_id": "fluorine_doped_silica",
                            "radius_um": 8.4,
                            "color": "#f59e0b",
                        },
                        {
                            "id": "outer_cladding",
                            "name": "Outer Cladding",
                            "material_id": "silica_fused",
                            "radius_um": 62.5,
                            "color": "#818cf8",
                        },
                    ],
                ),
            ),
            GeometryPreset(
                id="coated_telecom_fiber",
                label="Coated Telecom Fiber",
                description="Practical telecom stack with polymer coating around a standard glass fiber.",
                geometry=FiberGeometry(
                    name="Coated Telecom Fiber",
                    layers=[
                        {
                            "id": "core",
                            "name": "Core",
                            "material_id": "germania_doped_silica",
                            "radius_um": 4.1,
                            "color": "#38bdf8",
                        },
                        {
                            "id": "cladding",
                            "name": "Cladding",
                            "material_id": "silica_fused",
                            "radius_um": 62.5,
                            "color": "#818cf8",
                        },
                        {
                            "id": "coating",
                            "name": "Coating",
                            "material_id": "polyimide_coating",
                            "radius_um": 72.5,
                            "color": "#2dd4bf",
                        },
                    ],
                    show_jacket_overlay=True,
                ),
            ),
            GeometryPreset(
                id="bragg_radial_stack",
                label="Bragg Radial Stack",
                description="Alternating concentric shells for photonic bandgap style round-fiber studies.",
                geometry=FiberGeometry(
                    name="Bragg Radial Stack",
                    layers=[
                        {
                            "id": "core",
                            "name": "Core",
                            "material_id": "air",
                            "radius_um": 6.0,
                            "color": "#111827",
                        },
                        {
                            "id": "high_1",
                            "name": "High Shell 1",
                            "material_id": "germania_doped_silica",
                            "radius_um": 6.9,
                            "color": "#38bdf8",
                        },
                        {
                            "id": "low_1",
                            "name": "Low Shell 1",
                            "material_id": "silica_fused",
                            "radius_um": 8.2,
                            "color": "#818cf8",
                        },
                        {
                            "id": "high_2",
                            "name": "High Shell 2",
                            "material_id": "germania_doped_silica",
                            "radius_um": 9.1,
                            "color": "#22c55e",
                        },
                        {
                            "id": "low_2",
                            "name": "Low Shell 2",
                            "material_id": "silica_fused",
                            "radius_um": 10.4,
                            "color": "#f59e0b",
                        },
                        {
                            "id": "high_3",
                            "name": "High Shell 3",
                            "material_id": "germania_doped_silica",
                            "radius_um": 11.3,
                            "color": "#fb7185",
                        },
                        {
                            "id": "low_3",
                            "name": "Low Shell 3",
                            "material_id": "silica_fused",
                            "radius_um": 12.6,
                            "color": "#2dd4bf",
                        },
                    ],
                ),
            ),
        ]
