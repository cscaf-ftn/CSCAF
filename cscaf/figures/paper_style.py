from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


class PaperStyle:
    DPI = 600
    FIGURE_SIZE = (6.0, 3.6)
    GREY, ACCENT, LIGHT = "#444444", "#1f4e79", "#c9d7e4"
    BLUE, ORANGE = "#2b74b8", "#d55e00"
    GREEN, BAND = "#009e73", "#c9d7e4"

    _COMMON = {"font.size": 9, "axes.grid": True, "grid.alpha": 0.3, "axes.spines.top": False,
               "axes.spines.right": False}

    @classmethod
    def methodology(cls) -> None:
        plt.rcParams.update({**cls._COMMON, "figure.autolayout": True})

    @classmethod
    def results(cls) -> None:
        plt.rcParams.update({**cls._COMMON, "figure.autolayout": False})

    @staticmethod
    def subplots(*args, **kwargs):
        return plt.subplots(*args, **kwargs)

    @classmethod
    def save(cls, figure, output: Path, tight: bool = False) -> Path:
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        if tight:
            figure.savefig(output, dpi=cls.DPI, bbox_inches="tight")
        else:
            figure.savefig(output, dpi=cls.DPI)
        plt.close(figure)
        return output
