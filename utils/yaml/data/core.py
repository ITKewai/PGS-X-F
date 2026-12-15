"""Calcolo e decodifica degli indirizzi SYSTEM PGSX."""
from __future__ import annotations

from typing import Any, List, Optional, Tuple

from utils.yaml.data.costants import (
    SYSTEM_BLOCK_STEP, SYSTEM_TYPE, SYSTEM_TYPE_REV, SYSTEM_STEP,
    SYSTEM_FIELDS, SYSTEM_FIELD_NAMES, MAX_OBJECT_INDEX, FIELD_OBJECT_LIMIT,
    AXIS_GROUP_BASE, ALARM_GROUP_BASE, BASE_AXIS, BASE_ALARM,
    AXIS_GROUP_STEP, ALARM_GROUP_STEP, AXIS_GROUPS_ORDER, ALARM_GROUPS_ORDER,
)


def key_for_value(d, value):
    for k, v in d.items():
        if v == value:
            return k
    raise KeyError(f"Value {value!r} not found")


def _type_name(sys_type: str | int) -> str:
    if isinstance(sys_type, str):
        kind = sys_type.strip().upper()
    elif type(sys_type) is int:
        kind = SYSTEM_TYPE_REV.get(sys_type, "")
    else:
        raise TypeError("sys_type deve essere il nome o il codice numerico del tipo")
    if kind not in SYSTEM_TYPE:
        raise ValueError(f"Tipo di sistema sconosciuto: {sys_type}")
    if kind not in SYSTEM_STEP:
        raise ValueError(f"Tipo {kind} non supportato dalla codifica SYSTEM verificata")
    return kind


def make_system_addr(sys_type: str | int, field: str | int, obj_index: int) -> int:
    """Codifica systyp * 2048 + elemind * step + objind con validazione.

    Non usare il passo 256 per AXIS/FEEDBACK/INPUT/OUTPUT/MOTOR/PID: in
    questo progetto usano 64. TOOLSET/ALARM/MAINT/BOOLSYSTEM usano 256.
    """
    kind = _type_name(sys_type)
    step = SYSTEM_STEP[kind]
    if isinstance(field, str):
        field_name = field.strip().upper()
        field_index = SYSTEM_FIELDS.get(kind, {}).get(field_name)
        if field_index is None:
            raise KeyError(f"Campo SYSTEM sconosciuto: {kind}.{field}")
    elif type(field) is int:
        field_index = field
        field_name = SYSTEM_FIELD_NAMES.get(kind, {}).get(field_index)
    else:
        raise TypeError("field deve essere il nome o il codice numerico del campo")
    if type(obj_index) is not int:
        raise TypeError("obj_index deve essere un intero")
    if not 0 <= field_index < SYSTEM_BLOCK_STEP // step:
        raise ValueError(f"elemind fuori range per {kind}: {field_index}")
    if not 0 <= obj_index < step:
        raise ValueError(f"objind fuori fascia 0..{step - 1}: {obj_index}")
    maximum = MAX_OBJECT_INDEX.get(kind)
    if maximum is not None and obj_index > maximum:
        raise ValueError(f"objind fuori range per {kind} (0..{maximum}): {obj_index}")
    if field_name is not None:
        field_maximum = FIELD_OBJECT_LIMIT.get((kind, field_name))
        if field_maximum is not None and obj_index > field_maximum:
            raise ValueError(f"objind fuori range per {kind}.{field_name} (0..{field_maximum})")
    return SYSTEM_TYPE[kind] * SYSTEM_BLOCK_STEP + field_index * step + obj_index


def split_system_addr(addr: int) -> Optional[Tuple[int, int, int]]:
    """Scompone un indirizzo in (systyp, elemind, objind) senza inventare nomi."""
    if type(addr) is not int or addr < SYSTEM_BLOCK_STEP:
        return None
    systyp, within_block = divmod(addr, SYSTEM_BLOCK_STEP)
    kind = SYSTEM_TYPE_REV.get(systyp)
    step = SYSTEM_STEP.get(kind)
    if step is None:
        return None
    elemind, objind = divmod(within_block, step)
    return systyp, elemind, objind


def parse_system_addr(addr: int) -> Optional[Tuple[str, str, int]]:
    """Restituisce (tipo, campo, objind) soltanto per indirizzi riconosciuti."""
    raw = split_system_addr(addr)
    if raw is None:
        return None
    systyp, elemind, objind = raw
    kind = SYSTEM_TYPE_REV[systyp]
    field_name = SYSTEM_FIELD_NAMES.get(kind, {}).get(elemind)
    if field_name is None or objind > MAX_OBJECT_INDEX.get(kind, SYSTEM_STEP[kind] - 1):
        return None
    if objind > FIELD_OBJECT_LIMIT.get((kind, field_name), SYSTEM_STEP[kind] - 1):
        return None
    return kind, field_name, objind


def make_axis_sys_addr(group: str, axis_index: int) -> int:
    return make_system_addr("AXIS", group, axis_index)


def parse_axis_sys_addr(addr: int) -> Optional[Tuple[str, int]]:
    parsed = parse_system_addr(addr)
    return (parsed[1], parsed[2]) if parsed and parsed[0] == "AXIS" else None


def make_alarm_sys_addr(group: str, alarm_index: int) -> int:
    return make_system_addr("ALARM", group, alarm_index)


def parse_alarm_sys_addr(addr: int) -> Optional[Tuple[str, int]]:
    parsed = parse_system_addr(addr)
    return (parsed[1], parsed[2]) if parsed and parsed[0] == "ALARM" else None


def decode_system_addr(addr: int) -> Optional[str]:
    parsed = parse_system_addr(addr)
    if parsed is None:
        return None
    kind, field_name, objind = parsed
    return f"{kind}.{field_name}[{objind}]"


def validate_system_index(sys_type: str, index: int) -> None:
    kind = sys_type.strip().upper()
    if type(index) is not int:
        raise TypeError("index deve essere un intero")
    max_index = MAX_OBJECT_INDEX.get(kind)
    if kind == "AXISREAL":  # compatibilita' della vecchia API sysref
        max_index = MAX_OBJECT_INDEX["AXIS"]
    if max_index is None:
        raise ValueError(f"Tipo di sistema sconosciuto o senza limite noto: {sys_type}")
    if not 0 <= index <= max_index:
        raise ValueError(f"{kind} index fuori range (0..{max_index}): {index}")


def sysref(sys_type: str, field: str, index: int) -> str:
    """Rappresentazione leggibile. Per i tipi SYSTEM noti valida campo e indice."""
    kind = sys_type.strip().upper()
    field = field.strip().upper()
    validate_system_index(kind, index)
    fields = SYSTEM_FIELDS.get(kind)
    if fields and field not in fields:
        raise KeyError(f"Campo SYSTEM sconosciuto: {kind}.{field}")
    limit = FIELD_OBJECT_LIMIT.get((kind, field))
    if limit is not None and index > limit:
        raise ValueError(f"{kind}.{field} index fuori range (0..{limit})")
    return f"{kind}.{field}[{index}]"


def find_section(root: Any, keys: List[str]) -> Optional[List[list]]:
    """
    Cerca ricorsivamente tutte le occorrenze di chiavi in `keys` (case-insensitive)
    in qualunque punto della struttura (dict o list). Ogni valore trovato che sia
    una LISTA 'riga' (es. un singolo DI) viene aggiunto al risultato.
    Se il valore è una lista di liste, le appiattisce.
    Restituisce una lista di liste oppure None se non trova nulla.
    """
    targets = {k.lower() for k in keys}
    found: List[list] = []

    def is_row(x: Any) -> bool:
        # una "riga" è una lista i cui elementi NON sono dict/list annidati
        return isinstance(x, list) and all(not isinstance(e, (list, dict)) for e in x)

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                # se la chiave è tra quelle cercate, prova a raccogliere il valore
                if k.lower() in targets:
                    if is_row(v):
                        found.append(v)  # es. {'di': [ ... campi ... ]}
                    elif isinstance(v, list):
                        # potrebbe essere una lista di righe: [[...],[...],...]
                        rows = [list(el) for el in v if is_row(el)]
                        if rows:
                            found.extend(rows)
                # continua a scendere comunque
                walk(v)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(root)
    return found or None


def find_axis_int_lists(root: Any) -> List[List[Any]]:
    """
    Ritorna tutte le liste 'int' appartenenti a nodi 'axis'.
    Un nodo 'axis' è un dict che contiene la chiave 'axis' (es. 'axis': [NAME])
    e a fianco una chiave 'int' che è una lista di interi.
    """
    axis_ints: List[List[Any]] = []

    def walk(node: Any, under_axis: bool = False) -> None:
        if isinstance(node, dict):
            # un livello è "axis" se ha la chiave 'axis' (come da struttura mostrata)
            is_axis_here = under_axis or ('axis' in node and isinstance(node.get('axis'), list))
            # se siamo su un livello axis e troviamo 'int' come lista, raccogliamo
            if is_axis_here and isinstance(node.get('int'), list):
                axis_ints.append(node['int'])
            # continua discesa
            for k, v in node.items():
                walk(v, under_axis=is_axis_here or (k == 'axis'))
        elif isinstance(node, list):
            for item in node:
                walk(item, under_axis=under_axis)

    walk(root, under_axis=False)
    return axis_ints
