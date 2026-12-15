"""Costanti per gli indirizzi SYSTEM, derivate dalle costanti esportate da TIA.

Per PGSX 0.25.50.6.5 la codifica usa un blocco di 2048 indirizzi per
``systyp``. I campi di systyp 1..6 hanno passo 64; 7..10 passo 256.

Non presumere che questo schema sia valido per versioni TIA successive:
nuovi tipi (es. SYSTEMREAL) richiedono una verifica della logica PLC.

HMI: IOSysPage_SetName
"""

from utils.exports import tia_constants as tc

SYSTEM_BLOCK_STEP = 2048
AXIS_GROUP_STEP = 64
ALARM_GROUP_STEP = 256  # passo comune ai gruppi SYSTEM 8..10
BASE_AXIS = SYSTEM_BLOCK_STEP * tc.IO_SYSTYPE_AXIS
BASE_ALARM = SYSTEM_BLOCK_STEP * tc.IO_SYSTYPE_ALARM


def _constant_map(module, prefix: str) -> dict[str, int]:
    """Restituisce nome -> numero *reale*, senza rinumerare con enumerate."""
    return {
        name[len(prefix):]: value
        for name, value in vars(module).items()
        if name.startswith(prefix) and type(value) is int and value >= 0
    }


SYSTEM_TYPE = dict(sorted(_constant_map(tc, "IO_SYSTYPE_").items(), key=lambda p: p[1]))
SYSTEM_TYPE_REV = {value: name for name, value in SYSTEM_TYPE.items()}
if len(SYSTEM_TYPE_REV) != len(SYSTEM_TYPE):
    raise ValueError("IO_SYSTYPE_* contiene identificativi duplicati: verificare la versione TIA")

# Questo schema è confermato per le vecchie codifiche incluse nel progetto.
# Nel progetto TIA allegato la decodifica HMI usa 7..15 a passo 256, ma
# non si estende qui ai nuovi tipi 13..15: occorre verificarne la codifica PLC.
STEP_BY_SYSTYPE = {**{i: AXIS_GROUP_STEP for i in range(1, 7)},
                   **{i: ALARM_GROUP_STEP for i in range(7, 11)}}
SYSTEM_STEP = {name: STEP_BY_SYSTYPE[number]
               for name, number in SYSTEM_TYPE.items() if number in STEP_BY_SYSTYPE}

FIELD_PREFIX = {
    "AXIS": "IO_SYSAXIS_",
    "FEEDBACK": "IO_SYSFB_",
    "INPUT": "IO_SYSINPUT_",
    "OUTPUT": "IO_SYSOUTPUT_",
    "MOTOR": "IO_SYSMOTOR_",
    "PID": "IO_SYSPID_",  # nessun campo con questo prefisso nella 0.25.50.6.5
    "TOOLSET": "IO_SYSTOOLSET_",
    "ALARM": "IO_SYSALARM_",
    "MAINT": "IO_SYSMAINT_",
    "BOOLSYSTEM": "IO_SYSBOOL_",
    "SYSTEMBOOL": "IO_SYSBOOL_",  # denominazione nelle versioni successive
}


def _build_groups(module, prefix: str, base: int, step: int):
    """Mantiene l'interfaccia originale: ordine indicizzato dal numero TIA."""
    fields = _constant_map(module, prefix)
    groups: list[str | None] = [None] * (max(fields.values(), default=-1) + 1)
    bases: dict[str, int] = {}
    for label, elemind in fields.items():
        if elemind >= SYSTEM_BLOCK_STEP // step:
            raise ValueError(f"{prefix}{label}={elemind} invade il blocco SYSTEM successivo")
        if groups[elemind] is not None:
            raise ValueError(
                f"{prefix}: {groups[elemind]} e {label} condividono elemind={elemind}. "
                "Scegliere un alias canonico verificando la codifica PLC."
            )
        groups[elemind] = label
        bases[label] = base + elemind * step
    return groups, bases


SYSTEM_FIELDS: dict[str, dict[str, int]] = {}
SYSTEM_FIELD_NAMES: dict[str, dict[int, str]] = {}
for _kind, _prefix in FIELD_PREFIX.items():
    if _kind not in SYSTEM_STEP:
        continue
    _fields = _constant_map(tc, _prefix)
    _reverse: dict[int, str] = {}
    for _field, _field_id in _fields.items():
        if _field_id >= SYSTEM_BLOCK_STEP // SYSTEM_STEP[_kind]:
            raise ValueError(f"{_kind}.{_field}={_field_id} supera la fascia del tipo")
        if _field_id in _reverse:
            raise ValueError(
                f"{_kind}: {_field} e {_reverse[_field_id]} hanno lo stesso codice {_field_id}. "
                "Verificare alias o modifica della convenzione PLC."
            )
        _reverse[_field_id] = _field
    SYSTEM_FIELDS[_kind] = _fields
    SYSTEM_FIELD_NAMES[_kind] = _reverse

# Nelle esportazioni il suffisso MAX_* è l'ultimo indice valido delle array
# TIA del tipo Array[0.."MAX_*"], NON il numero di elementi.
MAX_OBJECT_INDEX = {
    "AXIS": tc.MAX_ASSE,
    "FEEDBACK": tc.MAX_FEEDBACK,
    "INPUT": tc.MAX_INPUT,
    "OUTPUT": tc.MAX_OUTPUT,
    "MOTOR": tc.MAX_MOTORE,
    "PID": tc.MAX_PID,
    "TOOLSET": tc.MAX_TOOLSET,
    "ALARM": tc.MAX_ALARM,
    "MAINT": tc.MAX_MAINT,
    "BOOLSYSTEM": tc.MAX_STATOBOOL,
    "SYSTEMBOOL": tc.MAX_STATOBOOL,
}
# La versione 0.25.50.6.5 distingue i due campi BOOLSYSTEM.
FIELD_OBJECT_LIMIT = {
    ("BOOLSYSTEM", "STATUS"): tc.MAX_STATOBOOL,
    ("BOOLSYSTEM", "PARAM"): tc.MAX_PARAMBOOL,
    ("SYSTEMBOOL", "STATUS"): tc.MAX_STATOBOOL,
    ("SYSTEMBOOL", "PARAM"): tc.MAX_PARAMBOOL,
}

for _kind, _maximum in MAX_OBJECT_INDEX.items():
    _step = SYSTEM_STEP.get(_kind)
    if _step is not None and _maximum >= _step:
        raise ValueError(
            f"Versione TIA non supportata dalla formula attuale: {_kind} "
            f"arriva all'indice {_maximum}, ma il passo è {_step}. "
            "Necessario verificare la nuova codifica nel PLC."
        )

AXIS_GROUPS_ORDER, AXIS_GROUP_BASE = _build_groups(
    tc, "IO_SYSAXIS_", BASE_AXIS, AXIS_GROUP_STEP
)
ALARM_GROUPS_ORDER, ALARM_GROUP_BASE = _build_groups(
    tc, "IO_SYSALARM_", BASE_ALARM, ALARM_GROUP_STEP
)
MAINT_GROUPS_ORDER, MAINT_GROUP_BASE = _build_groups(
    tc, "IO_SYSMAINT_", SYSTEM_BLOCK_STEP * tc.IO_SYSTYPE_MAINT, ALARM_GROUP_STEP
)
_bool_type_id = SYSTEM_TYPE.get("BOOLSYSTEM", SYSTEM_TYPE.get("SYSTEMBOOL"))
if _bool_type_id is not None:
    BOOLSYSTEM_GROUPS_ORDER, BOOLSYSTEM_GROUP_BASE = _build_groups(
        tc, "IO_SYSBOOL_", SYSTEM_BLOCK_STEP * _bool_type_id, ALARM_GROUP_STEP
    )
else:
    BOOLSYSTEM_GROUPS_ORDER, BOOLSYSTEM_GROUP_BASE = [], {}
