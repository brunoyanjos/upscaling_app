"""Registered-oil lookups used by the oil-properties section.

Wraps the oil table and the laboratory IFT references so the widgets never
touch pandas directly. No Qt here.
"""

from __future__ import annotations

from dataclasses import dataclass

from upscaling_app.gui.i18n import tr
from upscaling_app.upscaling.ssdi.io.data import IFT_UNVERIFIED_OILS
from upscaling_app.upscaling.ssdi.physics.viscosity import (
    estimate_stabilized_viscosity,
)

CUSTOM_OIL_LABEL = "Custom oil"

IFT_TREATMENTS = (
    ("untreated", "Untreated"),
    ("corexit", "Corexit 9500A"),
    ("finasol", "Finasol IBC"),
)

_IFT_CONDITIONS = {
    "untreated": "Untreated oil, seawater, 50°C",
}
_IFT_DISPERSANT_CONDITION = "1% dispersant premixed in oil, seawater, 50°C"

_REFERENCE_TEMPERATURES_C = (20, 40, 50)


@dataclass(frozen=True)
class IftReference:
    message: str
    value_mnm: float | None = None

    @property
    def available(self) -> bool:
        return self.value_mnm is not None


class OilCatalog:
    def __init__(self, oils, ift_references) -> None:
        self.oils = oils
        self.ift_references = ift_references

        self._registered = [
            (int(oil.oil_id), f"{oil.oil_id} — {oil.oil_name}")
            for oil in oils.itertuples(index=False)
        ]

    @property
    def options(self) -> list[tuple[int | None, str]]:
        """Picker entries; built on demand so "Custom oil" follows the language."""
        return [(None, tr(CUSTOM_OIL_LABEL)), *self._registered]

    def label(self, oil_id: int | None) -> str:
        return dict(self._registered).get(oil_id, tr(CUSTOM_OIL_LABEL))

    def record(self, oil_id: int):
        oil = self.oils.loc[self.oils["oil_id"] == oil_id]
        if len(oil) != 1:
            raise ValueError(f"Expected one registered oil: {oil_id}")
        return oil.iloc[0]

    def density_text(self, oil_id: int) -> str:
        return f"{float(self.record(oil_id)['density']):g}"

    def _reference_viscosities_pa_s(self, oil_id: int) -> tuple[float, ...]:
        record = self.record(oil_id)
        return tuple(
            float(record[f"dynamic_viscosity_{t}c_est"])
            for t in _REFERENCE_TEMPERATURES_C
        )

    def reference_text(self, oil_id: int | None) -> str:
        """Hint shown under the oil selector."""
        if oil_id is None:
            return tr("Custom oil — enter the properties manually.")

        mu20, mu40, mu50 = (
            value * 1e3 for value in self._reference_viscosities_pa_s(oil_id)
        )
        return tr(
            "Estimated dynamic viscosity — 20°C: {mu20} mPa·s  |  40°C: {mu40} mPa·s  |  "
            "50°C: {mu50} mPa·s.  Estimated using density at 15°C. "
            "Enter the viscosity at release conditions.",
            mu20=f"{mu20:.2f}",
            mu40=f"{mu40:.2f}",
            mu50=f"{mu50:.2f}",
        )

    def estimate_viscosity(
        self, oil_id: int | None, temperature_text: str
    ) -> tuple[str, str]:
        """Return (field value in mPa·s, explanatory note).

        Raises ValueError with a message meant for the user.
        """
        if oil_id is None:
            raise ValueError(tr("Select a registered oil to estimate viscosity."))

        try:
            temperature_c = float(temperature_text.strip())
        except ValueError:
            raise ValueError(tr("Enter a valid oil temperature.")) from None

        try:
            viscosities = self._reference_viscosities_pa_s(oil_id)
        except ValueError:
            raise ValueError(tr("Registered oil properties not found.")) from None

        mu_mpas = (
            estimate_stabilized_viscosity(
                temperature_c=temperature_c,
                viscosities_pa_s=viscosities,
            )
            * 1e3
        )

        note = tr(
            "Estimated viscosity at {temperature}°C: {mu} mPa·s. Stabilized-oil estimate, "
            "using reference viscosities derived with density at 15°C. "
            "Not corrected for dissolved gas.",
            temperature=f"{temperature_c:g}",
            mu=f"{mu_mpas:.4f}",
        )
        return f"{mu_mpas:.4f}", note

    def ift_reference(self, oil_id: int | None, treatment: str) -> IftReference:
        if oil_id is None:
            return IftReference(
                tr("Select a registered oil to view laboratory references.")
            )

        if oil_id in IFT_UNVERIFIED_OILS:
            return IftReference(
                tr(
                    "Source discrepancy detected for this oil. "
                    "Automatic IFT reference use is temporarily disabled."
                )
            )

        ift = self.ift_references.get((oil_id, treatment))
        if ift is None:
            return IftReference(tr("No laboratory reference for this treatment."))

        condition = tr(_IFT_CONDITIONS.get(treatment, _IFT_DISPERSANT_CONDITION))
        ift_mnm = ift * 1e3
        return IftReference(
            tr(
                "Laboratory IFT: {value} mN/m  ·  {condition}",
                value=f"{ift_mnm:.4g}",
                condition=condition,
            ),
            value_mnm=ift_mnm,
        )
