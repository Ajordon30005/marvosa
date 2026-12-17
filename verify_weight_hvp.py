"""Verification for direct numerical model -> HVP filter derivation."""
import ast
import os
import sys
from decimal import Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'hcl-ai', 'engine'))
sys.path.insert(0, os.path.join(HERE, 'hcl-ai', 'mind'))

from weight_hvp import (DerivedWeightFilter, MSCALE, PSCALE,
                        processor_to_memory_fp, value_to_processor_fp,
                        weight_to_fbit)
import hcl_memory as VM


def main():
    # Exact decimal ingress and explicit P -> M projection.
    p = value_to_processor_fp('-0.125')
    assert p == -(PSCALE // 8)
    assert processor_to_memory_fp(p) == -(MSCALE // 8)
    _, neg = weight_to_fbit('-0.125')
    assert neg.phase_frac == (MSCALE - MSCALE // 8) % MSCALE
    assert neg.amp == MSCALE // 8

    tensors = {
        'embed.weight': [[0, Decimal('0.25')], [Decimal('-0.5'), 1]],
        'bias': [0.125, -0.25],
    }
    params = {'hidden_size': 2, 'num_layers': 1}
    a = DerivedWeightFilter()
    ra = a.derive(tensors, params)
    assert ra['alpha_ok'] and ra['uses_byte_braid'] is False
    assert ra['invariants']['scalar_count'] == 8
    assert ra['invariants']['tensor_count'] == 2
    assert ra['invariants']['parameter_count'] == 2
    assert VM.HCLMemory.from_expression(ra['line']).to_expression() == ra['line']

    # Mapping order is not a hidden coordinate: sorted names make derivation stable.
    b = DerivedWeightFilter()
    rb = b.derive(dict(reversed(list(tensors.items()))), dict(reversed(list(params.items()))))
    assert rb['line'] == ra['line']
    assert rb['invariants']['digest'] == ra['invariants']['digest']

    c = DerivedWeightFilter()
    rc = c.derive({'embed.weight': [[0, Decimal('0.251')], [Decimal('-0.5'), 1]]}, params)
    assert rc['line'] != ra['line']
    assert rc['invariants']['digest'] != ra['invariants']['digest']

    src = open(os.path.join(HERE, 'hcl-ai', 'mind', 'weight_hvp.py')).read()
    tree = ast.parse(src)
    calls = [node for node in ast.walk(tree)
             if isinstance(node, ast.Call) and getattr(node.func, 'id', '') == 'bytes_to_braid']
    imports = [node for node in ast.walk(tree)
               if isinstance(node, (ast.Import, ast.ImportFrom))
               and 'bytes_to_braid' in ast.unparse(node)]
    assert not calls and not imports
    print('ALL CHECKS PASSED — weights and numeric parameters derive directly')
    print('into fixed coordinates, FBit waves, the HVP filter point, and line.')
    print(ra['line'])


if __name__ == '__main__':
    main()
