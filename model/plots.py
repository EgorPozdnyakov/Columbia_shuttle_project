"""Пять графиков сравнения модели и KSP за первые 200 секунд."""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from . import data, physics


def draw_graph(calculated, measured, path, x_key, y_key, xlabel, ylabel,
               x_scale=1, y_scale=1):
    fig, ax = plt.subplots(figsize=(9, 5), layout="constrained")
    ax.plot([row[x_key] / x_scale for row in calculated],
            [row[y_key] / y_scale for row in calculated],
            color="tab:blue", linewidth=2, label="Модель")
    ax.scatter([row[x_key] / x_scale for row in measured],
               [row[y_key] / y_scale for row in measured],
               color="tab:orange", s=10, alpha=0.7, label="KSP")
    ax.set(xlabel=xlabel, ylabel=ylabel)
    if x_key == "t":
        ax.set_xlim(0, physics.T_END)
    else:
        ax.set_aspect("equal", adjustable="box")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.savefig(path, dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("flight_id", nargs="?", default=data.FLIGHT.parent.name,
                        help="Идентификатор полёта в папке results")
    args = parser.parse_args()
    folder = Path(__file__).resolve().parent.parent / "results" / args.flight_id

    prepared = data.load(folder / "flight.csv")
    rows = prepared["rows"]
    measured=[]
    for t in range(0, 201, 2):
        nearest = min(rows, key=lambda row: abs(row["t"] - t))
        measured.append(nearest)
    calculated = physics.simulate(prepared, dt=physics.DT, t_end=physics.T_END)
    graphs = folder / "graphs"
    graphs.mkdir(exist_ok=True)

    time_label = "Время t, с"
    draw_graph(calculated, measured, graphs / "altitude.png", "t", "h",
               time_label, "Высота h, км", y_scale=1000)
    draw_graph(calculated, measured, graphs / "speed.png", "t", "v",
               time_label, "Скорость V, м/с")
    draw_graph(calculated, measured, graphs / "mass.png", "t", "m",
               time_label, "Масса m, т", y_scale=1000)
    draw_graph(calculated, measured, graphs / "trajectory.png", "x", "y",
               "Координата x, км", "Координата y, км", x_scale=1000, y_scale=1000)
    draw_graph(calculated, measured, graphs / "drag.png", "t", "drag",
               time_label, "Сила сопротивления, кН", y_scale=1000)
    print(f"Сохранено 5 графиков: {graphs}")


if __name__ == "__main__":
    main()
