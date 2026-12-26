"""Strict JSON boundary. All measurements become integer millionths of the job unit."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

SCALE = 1_000_000
MAX_PARTS = 2_000
MAX_STOCK_ROWS = 4_096
MAX_INVENTORY_ROWS = MAX_STOCK_ROWS + MAX_PARTS
MAX_FILE_BYTES = 8 * 1024 * 1024
DECIMAL = re.compile(r"[0-9]{1,9}(?:\.[0-9]{1,6})?")


class Invalid(ValueError):
    """A job, inventory, or plan does not meet the contract."""


class _Real(str):
    """Preserve the exact spelling of a JSON decimal, distinct from a string."""


def _object(pairs: list[tuple[str, object]]) -> dict:
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise Invalid(f"duplicate JSON key: {k!r}")
        obj[k] = v
    return obj


def _invalid_number(token: str) -> None:
    raise Invalid(f"non-finite number: {token}")


def read_json(path: Path) -> dict:
    with path.open("rb") as f:
        data = f.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise Invalid(f"{path}: file exceeds {MAX_FILE_BYTES} bytes")
    try:
        return json.loads(
            data.decode("utf-8-sig"),
            object_pairs_hook=_object,
            parse_float=_Real,
            parse_constant=_invalid_number,
        )
    except (ValueError, RecursionError) as e:
        raise Invalid(f"{path}: {e}") from e


def dump(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def measure(value: object, field: str, *, positive: bool = False) -> int:
    if type(value) not in (str, int, _Real) or not DECIMAL.fullmatch(str(value)):
        raise Invalid(f"{field}: use 1–9 digits, optional decimal point and 1–6 places")
    whole, _, fraction = str(value).partition(".")
    result = int(whole) * SCALE + int(fraction.ljust(6, "0"))
    if positive and result == 0:
        raise Invalid(f"{field}: must be positive")
    return result


def fmt(n: int) -> str:
    """Canonical decimal; also handles totals that exceed a single bar's input limit."""
    if n < 0:
        return "-" + fmt(-n)
    whole, fraction = divmod(n, SCALE)
    return f"{whole}.{fraction:06d}".rstrip("0").rstrip(".")


def _keys(obj: dict, required: set[str], optional: set[str], where: str) -> None:
    if not isinstance(obj, dict):
        raise Invalid(f"{where}: expected an object")
    missing = required - obj.keys()
    unknown = obj.keys() - required - optional
    if missing:
        raise Invalid(f"{where}: missing {sorted(missing)}")
    if unknown:
        raise Invalid(f"{where}: unknown {sorted(unknown)}")


def _name(text: str, field: str) -> str:
    if (
        type(text) is not str
        or not 1 <= len(text) <= 64
        or not text.isprintable()
        or text != text.strip()
    ):
        raise Invalid(f"{field}: expected 1–64 printable characters without outer spaces")
    return text


@dataclass(frozen=True)
class Stock:
    id: str
    profile: str
    length: int
    qty: int
    kind: str


@dataclass(frozen=True)
class Part:
    id: str
    profile: str
    length: int
    qty: int


@dataclass(frozen=True)
class Job:
    name: str
    unit: str
    kerf: int
    trim_start: int
    trim_end: int
    save_at: int
    stock: tuple[Stock, ...]
    parts: tuple[Part, ...]

    @property
    def trim(self) -> int:
        return self.trim_start + self.trim_end


def _rows(data: list, key: str, limit: int) -> list:
    if not isinstance(data, list) or len(data) > limit:
        raise Invalid(f"{key}: expected an array, maximum {limit} rows")
    rows = []
    for i, row in enumerate(data):
        field = f"{key}[{i}]"
        optional = {"kind"} if key == "stock" else set()
        _keys(row, {"id", "profile", "length", "qty"}, optional, field)
        ident = _name(row["id"], f"{field}.id")
        profile = _name(row["profile"], f"{field}.profile")
        length = measure(row["length"], f"{field}.length", positive=True)
        qty = row["qty"]
        if type(qty) is not int or not 1 <= qty <= 10000:
            raise Invalid(f"{field}.qty: expected an integer in 1..10000")
        if key == "stock":
            kind = row.get("kind", "new")
            if kind not in ("new", "remnant"):
                raise Invalid(f"{field}.kind: expected 'new' or 'remnant'")
            rows.append(Stock(ident, profile, length, qty, kind))
        else:
            rows.append(Part(ident, profile, length, qty))
    return rows


def _unique(rows: list, key: str) -> None:
    seen: set[str] = set()
    for row in rows:
        if row.id in seen:
            raise Invalid(f"{key}: duplicate id {row.id!r}")
        seen.add(row.id)


def parse_job(data: dict, inventory: dict | None = None) -> Job:
    _keys(
        data,
        {"name", "unit", "kerf", "save_at", "parts"},
        {"trim_start", "trim_end", "stock"},
        "job",
    )
    name = _name(data["name"], "name")
    unit = data["unit"]
    if unit not in ("mm", "in"):
        raise Invalid("unit: expected 'mm' or 'in'")
    kerf = measure(data["kerf"], "kerf")
    start = measure(data.get("trim_start", 0), "trim_start")
    end = measure(data.get("trim_end", 0), "trim_end")
    save_at = measure(data["save_at"], "save_at")
    stock = _rows(data.get("stock", []), "stock", MAX_STOCK_ROWS)
    if inventory is not None:
        _keys(inventory, {"schema", "unit", "stock"}, set(), "inventory")
        if inventory["schema"] != "kerfwise.inventory/1" or inventory["unit"] != unit:
            raise Invalid("inventory: expected kerfwise.inventory/1 and same unit as job")
        stock.extend(_rows(inventory["stock"], "stock", MAX_INVENTORY_ROWS))
    if len(stock) > MAX_STOCK_ROWS:
        raise Invalid(f"combined stock exceeds {MAX_STOCK_ROWS} rows; select a subset by profile")
    _unique(stock, "stock")
    parts = _rows(data["parts"], "parts", MAX_PARTS)
    _unique(parts, "parts")
    if not 1 <= sum(p.qty for p in parts) <= MAX_PARTS:
        raise Invalid(f"parts: expected 1..{MAX_PARTS} total pieces")
    return Job(name, unit, kerf, start, end, save_at, tuple(stock), tuple(parts))
