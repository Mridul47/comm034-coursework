from itertools import combinations

import pytest

from main import ANALYSES, run_analyses

# All ways to pick 1,2 or 3 analyses
ALL_CHOICES = [c for size in (1, 2, 3) for c in combinations(ANALYSES, size)]


@pytest.mark.parametrize("choices", ALL_CHOICES)
def test_only_chosen_analyses_run(tmp_path, choices):
    path = tmp_path / "sample.txt"
    path.write_text("The cat ran. The dog slept.", encoding="utf-8")
    assert set(run_analyses(path, choices)) == set(choices)