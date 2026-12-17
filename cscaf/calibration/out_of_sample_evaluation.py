from __future__ import annotations

import numpy as np

from cscaf.calibration.source import Source
from cscaf.calibration.threshold_calibration import ThresholdCalibration


class OutOfSampleEvaluation:
    MEASURES = ("precision", "recall", "specificity", "f1")

    def __init__(self, pairs: list[dict], population: dict):
        self.calibration = ThresholdCalibration(pairs, population)
        self.data = self.calibration.data

    @staticmethod
    def grid(grid_settings: dict) -> np.ndarray:
        return np.round(np.arange(grid_settings["min"], grid_settings["max"] + grid_settings["step"] / 2,
                                  grid_settings["step"]), 6)

    def select(self, grid_settings: dict, index: np.ndarray | None = None) -> float:
        grid = self.grid(grid_settings)
        return ThresholdCalibration.select_tau(grid, self.calibration.objective(grid, index), grid_settings["step"])

    @classmethod
    def _measures(cls, score, label, weight, threshold) -> dict:
        above = score >= threshold
        positive = label == 1
        tp, fp = (weight * (above & positive)).sum(), (weight * (above & ~positive)).sum()
        fn, tn = (weight * (~above & positive)).sum(), (weight * (~above & ~positive)).sum()
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        specificity = tn / (tn + fp) if tn + fp else float("nan")
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        return {"precision": float(precision), "recall": float(recall), "specificity": float(specificity),
                "f1": float(f1)}

    def measures_by_source(self, threshold, index: np.ndarray | None = None) -> dict:
        index = np.arange(len(self.data["score"])) if index is None else index
        score, label, source, weight = (self.data[k][index] for k in ("score", "label", "source", "weight"))
        threshold = threshold if np.isscalar(threshold) else np.asarray(threshold)[index]
        out = {}
        for position, member in enumerate(Source):
            mask = source == position
            if mask.any():
                out[member.value] = self._measures(score[mask], label[mask], weight[mask],
                                                   threshold if np.isscalar(threshold) else threshold[mask])
        out["mean_of_sources"] = {m: float(np.mean([out[s.value][m] for s in Source if s.value in out]))
                                  for m in self.MEASURES}
        return out

    def measures_at(self, threshold: float) -> dict:
        return self.measures_by_source(threshold)

    def stratified_folds(self, folds: int, rng: np.random.Generator) -> np.ndarray:
        assignment = np.empty(len(self.data["score"]), dtype=int)
        for cell in self.calibration.cell_indices():
            order = rng.permutation(cell)
            offset = rng.integers(folds)
            assignment[order] = (np.arange(len(order)) + offset) % folds
        return assignment

    @staticmethod
    def _summary(values: list[float], confidence: float) -> dict:
        low, high = (1 - confidence) / 2 * 100, (1 + confidence) / 2 * 100
        return {"mean": float(np.mean(values)),
                "ci": [float(np.percentile(values, low)), float(np.percentile(values, high))]}

    def cross_validate(self, grid_settings: dict, folds: int, repeats: int, seed: int, confidence: float) -> dict:
        rng = np.random.default_rng(seed)
        everything = np.arange(len(self.data["score"]))
        per_repeat, fold_taus = [], []
        for _ in range(repeats):
            assignment = self.stratified_folds(folds, rng)
            threshold_of_pair = np.empty(len(everything))
            for k in range(folds):
                tau_k = self.select(grid_settings, everything[assignment != k])
                fold_taus.append(tau_k)
                threshold_of_pair[assignment == k] = tau_k
            per_repeat.append(self.measures_by_source(threshold_of_pair))
        summary = {g: {m: self._summary([r[g][m] for r in per_repeat], confidence) for m in self.MEASURES}
                   for g in per_repeat[0]}
        return {"folds": folds, "repeats": repeats, "seed": seed, "measures": summary, "fold_taus": fold_taus}

    def optimism_bootstrap(self, grid_settings: dict, resamples: int, seed: int, confidence: float) -> dict:
        tau = self.select(grid_settings)
        apparent = self.measures_by_source(tau)
        rng = np.random.default_rng(seed)
        cells = self.calibration.cell_indices()
        optimism, taus = [], []
        for _ in range(resamples):
            index = np.concatenate([rng.choice(cell, size=len(cell), replace=True) for cell in cells])
            tau_b = self.select(grid_settings, index)
            taus.append(tau_b)
            on_boot, on_original = self.measures_by_source(tau_b, index), self.measures_by_source(tau_b)
            optimism.append({g: {m: on_boot[g][m] - on_original[g][m] for m in self.MEASURES} for g in on_boot})
        mean_optimism = {g: {m: float(np.nanmean([o[g][m] for o in optimism])) for m in self.MEASURES}
                         for g in apparent}
        corrected = {g: {m: apparent[g][m] - mean_optimism[g][m] for m in self.MEASURES} for g in apparent}
        return {"tau": tau, "resamples": resamples, "seed": seed, "apparent": apparent, "optimism": mean_optimism,
                "corrected": corrected, "tau_bootstrap": self._summary(taus, confidence)}

    def bootstrap_at(self, threshold: float, resamples: int, seed: int, confidence: float) -> dict:
        point = self.measures_by_source(threshold)
        rng, cells, draws = np.random.default_rng(seed), self.calibration.cell_indices(), []
        for _ in range(resamples):
            index = np.concatenate([rng.choice(c, len(c), replace=True) for c in cells])
            draws.append(self.measures_by_source(threshold, index))
        low, high = (1 - confidence) / 2 * 100, (1 + confidence) / 2 * 100
        return {s: {m: {"value": point[s][m],
                        "ci": [float(np.nanpercentile([d[s][m] for d in draws], low)),
                               float(np.nanpercentile([d[s][m] for d in draws], high))]}
                    for m in self.MEASURES} for s in point}
