from pathlib import Path

from cscaf.figures.paper_style import PaperStyle


class EmployerPairsFigure:
    def __init__(self, panels: list[dict], order: list[str], names: dict):
        self.panels = panels
        self.order = order
        self.names = names

    def draw(self, output: Path) -> Path:
        style, order = PaperStyle, self.order
        style.results()
        columns = 2
        rows = (len(self.panels) + columns - 1) // columns
        figure, grid = style.subplots(rows, columns, figsize=(6.3, 3.2 * rows), sharex=True, sharey=True,
                                      squeeze=False)
        axes = grid.ravel()
        for ax, panel in zip(axes, self.panels):
            values = [panel["coverage"][x] for x in order]
            colours = [style.ORANGE if x == panel["role"] else style.BAND for x in order]
            edges = [style.GREY if x in panel["declared"] else "none" for x in order]
            ax.barh(range(len(order)), values, color=colours, edgecolor=edges, linewidth=1.2)
            ax.set_xlim(0, 1)
            ax.set_xticks([0, 0.5, 1])
            ax.set_title(panel["title"], fontsize=8.5)
        for ax in axes[len(self.panels):]:
            ax.set_visible(False)
        for ax in grid[-1]:
            ax.set_xlabel("coverage C(r)", fontsize=9)
        grid[0][0].set_yticks(range(len(order)))
        grid[0][0].set_yticklabels([self.names[x] for x in order],
                                   fontsize=8.5)
        figure.tight_layout(w_pad=3.0, h_pad=1.5)
        return style.save(figure, output)
