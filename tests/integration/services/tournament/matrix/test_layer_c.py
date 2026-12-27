"""
Layer C of the matrix (see `cases.py`), the whole lifecycle per case,
one test per invariant.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from .cases import layer_c_cases
from .params import case_params, check_case


@pytest.mark.parametrize(('case', 'invariant'), case_params(layer_c_cases()))
def test_layer_c(matrix_env, case, invariant):
    check_case(case, invariant, matrix_env)
