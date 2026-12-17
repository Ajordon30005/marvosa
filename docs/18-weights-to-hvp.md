# 18 — Weights and parameters to the HVP filter

This is the MST path for turning an open-weight standard model into a native
MindHVP background field. It is numerical transduction, not input encoding.
The checkpoint's scalar values are decoded by a format-specific loader and
then enter this module as numbers. Raw checkpoint bytes are never passed to
`bytes_to_braid`.

## Coordinate derivation

The processor coordinate scale is `P = 10^40` and the memory coordinate scale
is `M = 10^30`. For a scalar model value `v`, the implementation uses exact
decimal quantization:

```text
x_P = floor(Decimal(str(v)) * P)
x_M = floor(x_P * M / P)
phase_frac = x_M mod M
amp = abs(x_M)
```

`(phase_frac, amp)` is the memory-scale FBit for that scalar. In particular,
`amp` is not `abs(x_M) // M`: `x_M` is already a fixed-point memory integer,
so integer-dividing it by `M` would discard all sub-unit model weights. Negative
values retain their sign through the phase sector (`x_M mod M`) while FBit
amplitude remains nonnegative.

For each tensor, scalar waves are folded in source order with the existing
memory `COMP` operator. Tensor waves and numeric configuration parameters are
then composed into `WeightHVPField`. The resulting composite is the model's
filter point. `MindHVP.derive_model_filter()` installs that composite into the
field anchor, so later native query waves meet the model-derived background:

```text
H_background <- COMP(H_background, H_model)
H_plus       = COMP(H_background, H_query)
```

The model-derived waves are not inserted into the live continuation registry;
therefore a parameter tensor cannot be mistaken for an observed continuation
path during MCL collapse.

## Invariant parameter space and line

`DerivedWeightFilter` returns a deterministic receipt containing:

- the seven-integer native compact field line;
- the filter point (`phase_frac`, `amp`, `n_w`, `writhe`, `jones_span`, `depth`);
- scalar/tensor/parameter counts;
- exact fixed-point sum, L1 sum, squared sum, phase sum, minimum and maximum;
- a SHA-256 commitment over canonical `(kind, name, index, x_M)` coordinate records;
- the native alpha check and `uses_byte_braid=False` assertion.

The compact line is a projection of the folded field, not a lossless encoding
of an arbitrary checkpoint. Different parameter sets can share the same seven
aggregate integers. To reconstruct the exact model filter, retain the source
checkpoint or a coordinate manifest and the line; the line is the compact
field identity and integrity-tagged state, not a replacement for all model
coordinates.

## API

```python
from weight_hvp import DerivedWeightFilter
from mind_hvp import HCLLanguageModel

receipt = DerivedWeightFilter().derive(
    weights={"layer.0.attn.q_proj.weight": numeric_values},
    parameters={"hidden_size": 64, "num_layers": 2},
)

mind = HCLLanguageModel(revive=False)
receipt = mind.derive_model_filter(weights, parameters)
print(receipt["line"])
```

`verify_weight_hvp.py` checks exact signed quantization, scale projection,
line round-trip, mapping-order determinism, sensitivity to changed weights,
and absence of byte-to-braid imports/calls. A real public
`hf-internal-testing/tiny-random-gpt2` safetensors checkpoint was also decoded
numerically in the sandbox: 64 tensors, 111,987 scalars, 19 numeric config
parameters, alpha verified, and no byte-to-braid use.
