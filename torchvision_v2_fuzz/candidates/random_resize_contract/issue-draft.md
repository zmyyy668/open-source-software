### 🐛 Describe the bug

`v2.RandomResize`'s docstring describes a square output with a size sampled from the inclusive `[min_size, max_size]` interval, but the implementation uses a half-open interval and returns an aspect-preserving short-edge resize. In addition, equal bounds crash inside `torch.randint`.

```python
import torch
import torchvision
from torchvision.transforms import v2

print(torch.__version__, torchvision.__version__)
image = torch.arange(2, dtype=torch.float32).reshape(1, 1, 2)

torch.manual_seed(0)
out = v2.RandomResize(2, 3, interpolation="nearest", antialias=None)(image)
print(tuple(out.shape))  # (1, 2, 4)

torch.manual_seed(0)
out = v2.RandomResize(3, 3, interpolation="nearest", antialias=None)(image)
```

Observed on torchvision 0.29.1, 0.29.2, and nightly 0.30.0.dev20261227 (torch 2.14.1+cpu, Python 3.14.4, Windows x64 CPU):

```text
(1, 2, 4)
Traceback (most recent call last):
  File "repro.py", line 40, in main
    out = v2.RandomResize(3, 3, interpolation="nearest", antialias=None)(image)
  File "torch/nn/modules/module.py", line 1783, in _wrapped_call_impl
    return self._call_impl(*args, **kwargs)
  File "torch/nn/modules/module.py", line 1794, in _call_impl
    return forward_call(*args, **kwargs)
  File "torchvision/transforms/v2/_transform.py", line 64, in forward
    params = self.make_params(
  File "torchvision/transforms/v2/_geometry.py", line 1457, in make_params
    size = int(torch.randint(self.min_size, self.max_size, ()))
RuntimeError: random_ expects 'from' to be less than 'to', but got from=3 >= to=3
```

Expected from the [current docstring](https://github.com/pytorch/vision/blob/4174d08e42fb04453a373a1208bb086913347adf/torchvision/transforms/v2/_geometry.py#L1392-L1458):

- `size = uniform_sample(min_size, max_size)`, `output_width = size`, `output_height = size`, with a closed interval `[min_size, max_size]`.
- For the examples above that means square outputs of `2x2` and `3x3`, respectively, instead of `2x4` and `RuntimeError`.

The first behavior appears intentional in the current test suite: `TestRandomResize::test_make_params` asserts that `params["size"]` is a one-element list and that `min_size <= size < max_size`. I am therefore not asking to silently change the established shorter-edge behavior. The public docstring should either state that behavior and the half-open interval, or the implementation and tests should be changed to the documented square-inclusive contract.

Independently of which contract is intended, `min_size == max_size` is currently accepted by the constructor and fails later with a low-level `RuntimeError`. If a strict half-open interval is intentional, validating `min_size < max_size` with a clear error would make the constraint explicit; if the documented closed interval is intended, equal endpoints should work.

The current source and docstring are unchanged on `main` at `4174d08e42fb04453a373a1208bb086913347adf`; I also reproduced both outputs with a current nightly wheel built from that development line.

### Versions

```text
PyTorch version: 2.14.1+cpu
TorchVision version: 0.29.1+cpu (also reproduced with 0.29.2+cpu and 0.30.0.dev20261227+cpu)
Python version: 3.14.4
OS: Windows x64, CPU-only
```
