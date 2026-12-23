from __future__ import annotations

import numpy as np

from perfdiff.models import ProfileTable


def simulate_table(
    n_functions: int = 200,
    n_pairs: int = 20,
    effects: dict[int, float] | None = None,
    drift_sd: float = 0.05,
    noise_sd: float = 0.03,
    rate: int = 100,
    sampling_noise: bool = True,
    seed: int = 0,
    noise_df: float | None = None,
    outlier_prob: float = 0.0,
    outlier_size: float = 0.3,
    order_effect: float = 0.0,
    randomize_order: bool = True,
    drift_trend: float = 0.0,
) -> ProfileTable:
    """Return a ProfileTable with known per-function effects.

    `effects` maps row index -> relative change, e.g. {3: 0.05}. Rows are sorted
    by true mean time, largest first, so row 0 is the most expensive function.

    Stress options, all off by default:
      noise_df         run noise from a Student t with this many degrees of
                       freedom (scaled by noise_sd) instead of a normal,
                       capped at a factor of 20 either way
      outlier_prob     chance that a run is hit by a machine-wide hiccup that
                       slows every function by up to `outlier_size` (uniform)
      order_effect     relative slowdown of the run that goes first in its pair
                       (cold caches); e.g. 0.05
      randomize_order  if False, old always runs first, so order effects and
                       trends bias the result instead of adding noise
      drift_trend      total relative slowdown from the first run of the session
                       to the last, e.g. 0.1 for thermal throttling
    """
    rng = np.random.default_rng(seed)
    effects = effects or {}
    for i in effects:
        if not 0 <= i < n_functions:
            raise ValueError(f"effect index {i} is outside 0..{n_functions - 1}")

    # True mean seconds per function: heavy-tailed, median 10 ms.
    base = np.sort(rng.lognormal(mean=np.log(0.01), sigma=1.5, size=n_functions))[::-1]
    effect = np.zeros(n_functions)
    for i, e in effects.items():
        effect[i] = e

    # Shared by both runs of a pair, so it cancels in new - old.
    drift = np.exp(rng.normal(0.0, drift_sd, size=n_pairs))
    shape = (n_functions, n_pairs)
    if noise_df is None:
        noise_old = rng.normal(0.0, noise_sd, size=shape)
        noise_new = rng.normal(0.0, noise_sd, size=shape)
    else:
        # Capped at 20x either way: very low df can otherwise overflow.
        cap = np.log(20.0)
        noise_old = np.clip(noise_sd * rng.standard_t(noise_df, size=shape), -cap, cap)
        noise_new = np.clip(noise_sd * rng.standard_t(noise_df, size=shape), -cap, cap)
    old = base[:, None] * drift * np.exp(noise_old)
    new = (base * (1 + effect))[:, None] * drift * np.exp(noise_new)

    # Run-level stresses use their own generator, so the default output for a
    # given seed does not change when they are off.
    stress = np.random.default_rng((seed, 1))
    old_first = stress.random(n_pairs) < 0.5 if randomize_order else np.ones(n_pairs, bool)
    pos_old = np.where(old_first, 0, 1)  # position within the pair
    pos_new = 1 - pos_old
    for side, pos in ((old, pos_old), (new, pos_new)):
        factor = 1 + order_effect * (pos == 0)
        run_index = 2 * np.arange(n_pairs) + pos
        factor = factor * (1 + drift_trend * run_index / max(2 * n_pairs - 1, 1))
        hit = stress.random(n_pairs) < outlier_prob
        factor = factor * (1 + hit * stress.uniform(0.0, outlier_size, size=n_pairs))
        side *= factor

    if sampling_noise:
        old = rng.poisson(old * rate) / rate
        new = rng.poisson(new * rate) / rate

    functions = [f"func_{i:03d}" for i in range(n_functions)]
    return ProfileTable(functions=functions, old=old, new=new)
