"""
Direct standard-model -> MindHVP filter derivation.

This module is deliberately *not* a byte transducer.  A checkpoint's scalar
values are numerical operators, so the conversion boundary is:

    value -> P-scale fixed point -> M-scale coordinate -> FBit -> COMP fold

`bytes_to_braid` is not imported or called here.  The resulting field is the
HVP mind's persistent background/filter; a query is composed with it later by
MindHVP's normal native path.

The compact seven-integer expression is a projection of the folded field, not
a lossless encoding of an arbitrary checkpoint.  `invariants` is the explicit
parameter-space receipt, and callers that need to reconstruct the filter must
retain the source checkpoint or a coordinate manifest as well as the line.
"""

from __future__ import annotations

import hashlib
import sys
from decimal import Decimal, InvalidOperation, ROUND_FLOOR
from numbers import Integral, Real
from typing import Iterable, Mapping, Any

_HERE = __import__('os').path.dirname(__import__('os').path.abspath(__file__))
_ENGINE = __import__('os').path.join(_HERE, '..', 'engine')
if _ENGINE not in sys.path:
    sys.path.insert(0, _ENGINE)

import hcl_memory as VM

MSCALE = VM.SCALE                 # memory coordinates: 10^30
PSCALE = 10 ** 40                 # processor/model ingress coordinates: 10^40


def _flatten(values: Any) -> Iterable[Any]:
    """Yield scalar tensor values without converting the tensor to bytes."""
    if isinstance(values, (str, bytes, bytearray)):
        raise TypeError('tensor values must be numeric, not bytes or text')
    if isinstance(values, (Integral, Real, Decimal)):
        yield values
        return
    try:
        iterator = iter(values)
    except TypeError as exc:
        raise TypeError(f'non-numeric tensor value: {values!r}') from exc
    for value in iterator:
        yield from _flatten(value)


def value_to_processor_fp(value: Any) -> int:
    """Quantize a numerical model value with signed floor semantics at P-scale."""
    if isinstance(value, bool):
        value = int(value)
    try:
        d = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise TypeError(f'cannot quantize model value {value!r}') from exc
    if not d.is_finite():
        raise ValueError(f'model value must be finite: {value!r}')
    return int((d * PSCALE).to_integral_value(rounding=ROUND_FLOOR))


def processor_to_memory_fp(processor_fp: int) -> int:
    """Project a P-scale integer to the M-scale lattice, preserving floor order."""
    return (int(processor_fp) * MSCALE) // PSCALE


def weight_to_fbit(value: Any) -> tuple[int, VM.FBit]:
    """Return the exact ingress coordinate and its memory-scale HCL wave."""
    processor_fp = value_to_processor_fp(value)
    memory_fp = processor_to_memory_fp(processor_fp)
    return memory_fp, VM.FBit(memory_fp % MSCALE, abs(memory_fp))


class WeightHVPField(VM.HCLMemory):
    """An HVP field whose terms are derived directly from model numerics."""

    def alpha_ok(self) -> bool:
        """Check the native memory alpha tag without introducing a new seal."""
        return abs(VM.ALPHA_INV - 137 * VM.SCALE) < VM.SCALE

    def add_wave(self, key: str, wave: VM.FBit, count: int) -> None:
        """Install one already-derived parameter/tensor wave using native COMP."""
        inv = {
            'n_w': 0,
            'writhe': 0,
            'jones_span': 2,
            'w_level': max(1, int(count)),
            'words': set(),
        }
        self._terms.append(VM.make_braid_term(key, wave, inv))
        self._braid_log.append({
            'op': 'COMP',
            'phase_frac': wave.phase_frac,
            'amp': wave.amp,
            'n_w': 0,
            'writhe': 0,
            'jones_span': 2,
        })
        self._composite = VM.hcl_comp(self._composite, wave)
        self._update_signature()


class DerivedWeightFilter:
    """Derive a standard model's numerical operators into one HVP background."""

    def __init__(self, field: WeightHVPField | None = None):
        self.field = field or WeightHVPField()
        self.invariants = {
            'coordinate_scale': 'M=10^30,P=10^40',
            'scalar_count': 0,
            'tensor_count': 0,
            'parameter_count': 0,
            'sum_fp': 0,
            'sum_abs_fp': 0,
            'sum_sq_fp': 0,
            'phase_sum': 0,
            'min_fp': None,
            'max_fp': None,
        }
        self._digest = hashlib.sha256()

    def _add_named(self, kind: str, name: str, values: Any) -> None:
        aggregate = VM.FBit.zero()
        count = 0
        for index, value in enumerate(_flatten(values)):
            memory_fp, wave = weight_to_fbit(value)
            aggregate = VM.hcl_comp(aggregate, wave)
            count += 1
            r = self.invariants
            r['scalar_count'] += 1
            r['sum_fp'] += memory_fp
            r['sum_abs_fp'] += abs(memory_fp)
            r['sum_sq_fp'] += memory_fp * memory_fp
            r['phase_sum'] = (r['phase_sum'] + (memory_fp % MSCALE)) % MSCALE
            r['min_fp'] = memory_fp if r['min_fp'] is None else min(r['min_fp'], memory_fp)
            r['max_fp'] = memory_fp if r['max_fp'] is None else max(r['max_fp'], memory_fp)
            self._digest.update(f'{kind}\0{name}\0{index}\0{memory_fp}\n'.encode())
        if count:
            self.field.add_wave(f'{kind}:{name}', aggregate, count)
            self.invariants['tensor_count' if kind == 'weight' else 'parameter_count'] += 1

    def derive(self, weights: Mapping[str, Any], parameters: Mapping[str, Any] | None = None) -> dict:
        """Derive all supplied tensors and numeric config parameters into the field.

        Values are consumed as numbers/iterables.  Checkpoint bytes must be
        decoded by the format-specific loader before this method is called;
        raw bytes are rejected so they cannot accidentally become braid input.
        """
        for name in sorted(weights):
            self._add_named('weight', str(name), weights[name])
        for name in sorted(parameters or {}):
            self._add_named('parameter', str(name), parameters[name])
        self.invariants['digest'] = self._digest.hexdigest()
        self.invariants['filter_point'] = {
            'phase_frac': self.field._composite.phase_frac,
            'amp': self.field._composite.amp,
            'n_w': self.field._sig['n_w'],
            'writhe': self.field._sig['writhe'],
            'jones_span': self.field._sig['jones_span'],
            'depth': self.field._sig['depth'],
        }
        return self.receipt()

    def receipt(self) -> dict:
        """Return the compact HVP line plus the full deterministic receipt."""
        return {
            'line': self.field.to_expression(),
            'filter_point': dict(self.invariants['filter_point'])
            if 'filter_point' in self.invariants else None,
            'invariants': dict(self.invariants),
            'alpha_ok': self.field.alpha_ok(),
            'uses_byte_braid': False,
        }


__all__ = [
    'MSCALE', 'PSCALE', 'WeightHVPField', 'DerivedWeightFilter',
    'value_to_processor_fp', 'processor_to_memory_fp', 'weight_to_fbit',
]
