import json

from app.domain.entities.instrument_result import InstrumentResult
from app.domain.entities.lab_message_record import LabMessageRecord
from app.domain.services.sample_code import order_number


def build_result_payload(
    record: LabMessageRecord, result: InstrumentResult, equipment_id: str, model: str
) -> str:
    """Brand-independent JSON. It carries no patient name or document: the order has them."""
    return json.dumps(
        {
            "mensaje_id": record.record_id,
            "equipo_id": equipment_id,
            "modelo": model,
            "muestra": result.sample_id,
            "muestra_valida": order_number(result.sample_id) is not None,
            "fecha": record.received_at.isoformat(),
            "tipo": "paciente",
            "resultados": [
                {
                    "codigo": item.code,
                    "valor": item.value,
                    "unidad": item.units,
                    "referencia": item.reference_range,
                    "marca": "~".join(item.flags) or None,
                }
                for item in result.observations
                if not item.is_image
            ],
        },
        ensure_ascii=False,
    )
