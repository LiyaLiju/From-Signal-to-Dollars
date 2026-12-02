"""Construct target weights for a $1bn account with a conic risk budget."""

import clarabel
import numpy as np
import pandas as pd
from scipy import sparse

from data.cost_model import Y_IMPACT, half_spread_bp
from .risk import fit_risk, return_history


AUM_M = 1_000.0
TE_ANNUAL = 0.045
NAME_LIMIT = 0.02
SECTOR_LIMIT = 0.05
ADV_LIMIT = 0.20
COST_HORIZON = 3
REFERENCE_ADV = 0.10
NUMERIC_TOL = 1e-7
DUST_WEIGHT = 1e-8   # small enough that dropping it keeps sector limits within NUMERIC_TOL


def _solve(benchmark, drift, alpha, risk, sector_matrix, capacity, linear_fee,
           quadratic_fee, *, repair=False, excess_budget=None):
    """Variables are active weights, absolute trades, and (in repair mode) excess trades."""
    n = len(benchmark)
    identity = sparse.eye(n, format="csc")
    offset = drift - benchmark
    # 1/2 * quadratic_fee * (active - offset)^2 + linear_fee * abs(trade)
    diagonal = quadratic_fee
    objective = np.r_[-alpha - diagonal * offset, linear_fee]
    if repair:
        objective = np.r_[objective, np.zeros(n)]
        if excess_budget is None:
            diagonal = np.zeros(n)
            objective = np.r_[np.zeros(2 * n), np.ones(n)]
    hessian = sparse.diags(np.r_[diagonal, np.zeros(len(objective) - n)], format="csc")

    def block(active, absolute=None, excess=None):
        zero = sparse.csc_matrix((active.shape[0], n))
        parts = [active, zero if absolute is None else absolute]
        if repair:
            parts.append(zero if excess is None else excess)
        return sparse.hstack(parts, format="csc")

    one = sparse.csc_matrix(np.ones((1, n)))
    empty = sparse.csc_matrix((n, n))
    active_lo = np.maximum(-benchmark, -NAME_LIMIT)
    active_hi = np.full(n, NAME_LIMIT)
    # Encode Gx <= h; excess can relax only the volume bound on a member trade.
    constraints = [block(identity), block(-identity), block(sector_matrix), block(-sector_matrix),
                   block(identity, -identity), block(-identity, -identity),
                   block(empty, identity, -identity)]
    limits = [active_hi, -active_lo, np.full(2 * sector_matrix.shape[0], SECTOR_LIMIT),
              offset, -offset, capacity]
    if repair:
        constraints.append(block(empty, excess=-identity))
        limits.append(np.zeros(n))
        if excess_budget is not None:
            constraints.append(block(sparse.csc_matrix((1, n)), excess=one))
            limits.append([excess_budget])

    # One equality for the budget and one second-order cone for monthly active risk.
    factor_map = sparse.vstack([risk.loadings.T, sparse.diags(np.sqrt(risk.specific))],
                               format="csc")
    soc_map = sparse.vstack([sparse.csc_matrix((1, n)), -factor_map], format="csc")
    inequalities = sparse.vstack(constraints, format="csc")
    matrix = sparse.vstack([block(one), inequalities, block(soc_map)], format="csc")
    rhs = np.concatenate([[0.0], *limits, [TE_ANNUAL / np.sqrt(12)], np.zeros(factor_map.shape[0])])
    cones = [clarabel.ZeroConeT(1), clarabel.NonnegativeConeT(inequalities.shape[0]),
             clarabel.SecondOrderConeT(soc_map.shape[0])]
    settings = clarabel.DefaultSettings()
    settings.verbose = False
    settings.max_threads = 1
    settings.tol_gap_abs = 1e-10
    settings.tol_feas = 1e-10
    return clarabel.DefaultSolver(hessian, objective, matrix, rhs, cones, settings).solve()


def _usable(solution):
    return solution.status in (clarabel.SolverStatus.Solved, clarabel.SolverStatus.AlmostSolved)


def _weights(args):
    solution = _solve(*args)
    excess_budget = 0.0
    repaired = False
    if solution.status in (clarabel.SolverStatus.PrimalInfeasible,
                           clarabel.SolverStatus.AlmostPrimalInfeasible):
        phase = _solve(*args, repair=True)
        if not _usable(phase):
            raise RuntimeError(f"Cannot find required liquidity exceptions: {phase.status}")
        excess_budget = max(0.0, phase.obj_val) + NUMERIC_TOL
        solution = _solve(*args, repair=True, excess_budget=excess_budget)
        repaired = True
    if not _usable(solution):
        raise RuntimeError(f"Checkpoint portfolio solver: {solution.status}")
    benchmark = args[0]
    raw = benchmark + np.asarray(solution.x[:len(benchmark)])
    if raw.min() < -NUMERIC_TOL or abs(raw.sum() - 1) > NUMERIC_TOL:
        raise RuntimeError("Solver violated the long-only budget")
    # Interior-point solutions leave many ~1e-9 positions; holding them is not a decision.
    weights = np.where(raw < DUST_WEIGHT, 0.0, raw)
    weights /= weights.sum()
    return weights, excess_budget, repaired


def build_weights(data, date, current_weights, forecast):
    date = pd.Timestamp(date)

    def at_date(name, column):
        table = data[name]
        return table.loc[table.date.eq(date)].set_index("company_id", verify_integrity=True)[column]

    bench = at_date("benchmark", "weight").sort_index()
    if (bench.empty or not np.isfinite(bench).all() or (bench < 0).any()
            or abs(bench.sum() - 1) > 1e-6):
        raise ValueError("Expected a fully invested current benchmark")
    bench = bench / bench.sum()   # remove floating point residue from benchmark CSV
    members = bench.index
    alpha = forecast["alpha"].reindex(members).to_numpy(dtype=float)
    if not np.isfinite(alpha).all():
        raise ValueError("Missing or nonfinite alpha for a benchmark member")

    sectors = data["sectors"]
    sector = sectors.loc[sectors.ipo_date <= date].set_index("company_id")["sector"]
    sector = sector.reindex(members).fillna("Unknown")
    industry, sector_names = pd.factorize(sector, sort=True)
    sectors_matrix = sparse.csc_matrix((np.ones(len(members)), (industry, np.arange(len(members)))),
                                       shape=(len(sector_names), len(members)))

    history = return_history(data["returns"], date)
    risk = fit_risk(history.reindex(columns=members), sector)
    daily_vol = history.tail(12).std().where(history.tail(12).count() >= 6) / np.sqrt(21)
    vol_default = daily_vol.median() if daily_vol.notna().any() else 0.08 / np.sqrt(21)
    vol = daily_vol.reindex(members).fillna(vol_default).to_numpy()
    def size(name, column):
        # Missing or nonpositive values take the month's median, as the engine's cost charge does.
        values = at_date(name, column).reindex(members)
        values = values.where(values > 0)
        if values.isna().all():
            raise ValueError(f"No usable {column} on {date.date()}")
        return values.fillna(values.median()).to_numpy()

    cap = size("market_cap", "market_cap")
    adv = size("liquidity", "adv_usd_m")
    spread = half_spread_bp(cap, date.year) / 1e4
    linear_fee = (spread + 0.5 * Y_IMPACT * vol * np.sqrt(REFERENCE_ADV)) / COST_HORIZON
    quadratic_fee = Y_IMPACT * vol * AUM_M / (adv * np.sqrt(REFERENCE_ADV) * COST_HORIZON)

    benchmark = bench.to_numpy()
    drift = current_weights.reindex(members, fill_value=0).to_numpy(dtype=float)
    capacity = ADV_LIMIT * adv / AUM_M
    args = (benchmark, drift, alpha, risk, sectors_matrix, capacity, linear_fee, quadratic_fee)
    weights, allowance, repaired = _weights(args)
    active = weights - benchmark
    predicted_te = risk.tracking_error(active)
    sector_active = float(np.max(np.abs(sectors_matrix @ active)))
    excess = np.maximum(np.abs(weights - drift) - capacity, 0.0)
    if (predicted_te > TE_ANNUAL + NUMERIC_TOL or sector_active > SECTOR_LIMIT + NUMERIC_TOL
            or np.abs(active).max() > NAME_LIMIT + NUMERIC_TOL
            or excess.sum() > allowance + NUMERIC_TOL):
        raise RuntimeError("Solver violated the portfolio risk, allocation or liquidity bounds")

    demand = risk.ideal_active(alpha)
    tc = np.nan
    if np.std(demand) > 1e-10 and np.std(active) > 1e-10:
        tc = float(np.corrcoef(active, demand)[0, 1])
    diagnostics = {
        "predicted_te_annual": predicted_te,
        "transfer_coefficient": tc,
        "active_share": float(np.abs(active).sum() / 2),
        "max_abs_active_weight": float(np.abs(active).max()),
        "max_abs_sector_active": sector_active,
        "forced_exit_weight": float(current_weights[~current_weights.index.isin(members)].sum()),
        "member_adv_excess_weight": float(excess.sum()),
        "liquidity_repair": repaired,
    }
    return pd.Series(weights, index=members, name="weight"), diagnostics
