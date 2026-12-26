from app.domain.services.instrument_driver import InstrumentDriver, InstrumentDriverRegistry
from app.infrastructure.drivers.hl7_field_map_driver import Hl7FieldMap, Hl7FieldMapDriver

GENERIC_DRIVER_ID = "hl7-generic"

# To support a new HL7 analyzer, add its field map here and assign the driver to a profile.
_DRIVERS: tuple[InstrumentDriver, ...] = (
    Hl7FieldMapDriver(GENERIC_DRIVER_ID, Hl7FieldMap()),
    # Dialect of "latest 530AL LIS communication": sends B&E / HEMAX5.
    Hl7FieldMapDriver("hemax53-hemax5", Hl7FieldMap(name=4)),
    # Dialect of "Communication Protocol for Hemax53": sends Biotoo / HA-5000.
    Hl7FieldMapDriver(
        "hemax53-ha5000",
        Hl7FieldMap(
            name=4,
            value=6,
            units=7,
            reference_range=8,
            flags=9,
            status=12,
            service=5,
            observed_at=9,
            patient_id=2,
        ),
    ),
    # Genrui KT-40 (3-part): standard OBX positions, sample ID typed into PID-3.
    Hl7FieldMapDriver(
        "genrui-kt40",
        Hl7FieldMap(sample_id_segment="PID", patient_id=2, normalize_codes=True),
    ),
)


class StaticDriverRegistry(InstrumentDriverRegistry):
    def __init__(self) -> None:
        self._drivers = {driver.driver_id: driver for driver in _DRIVERS}

    def get(self, driver_id: str) -> InstrumentDriver:
        return self._drivers.get(driver_id, self._drivers[GENERIC_DRIVER_ID])

    def driver_ids(self) -> tuple[str, ...]:
        return tuple(self._drivers)
