"""Generate a standalone SVG from the selected, metered pair."""

import json
from html import escape
from pathlib import Path

p = Path(__file__).parent / "results"


def read(n):
    return json.loads((p / n).read_text())


ev = read("evidence.json")
report = read("paired.totals.json")["Dispatch48"]
data = read("paired.json")["pairs"][0]
s = [
    '<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="826" viewBox="0 0 1040 826" font-family="Helvetica Neue,Arial,sans-serif">'
]


def rect(x, y, w, h, fill, r=4):
    s.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h}" rx="{r}" fill="{fill}"/>')


def text(x, y, t, size=16, color="#e8f1fa", weight=400, anchor="start"):
    s.append(
        f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{color}" font-weight="{weight}">{escape(str(t))}</text>'
    )


bg = "#101b2c"
line = "#22354c"
muted = "#a9bdd3"
gold = "#ffc575"
mint = "#5de1b6"
blue = "#77a6f5"
rect(0, 0, 1040, 826, bg, 0)
text(44, 48, "DISPATCH48    /    BLOOD IT SKY", 15, mint, 700)
text(995, 48, "30.12.2026    ·    1 пара", 15, muted, 400, "end")
text(44, 91, "Перенос расчётного ядра логистики на Blood", 32, "#ffffff", 700)
text(
    44,
    124,
    "Codex CLI 0.180.0     •     48 функций     •     240 открытых и 3 072 скрытых примера",
    18,
    muted,
)
for i, title in enumerate(["Время с финальной проверкой", "Стоимость по тарифам API, USD"]):
    y = 173 + 136 * i
    text(44, y, title, 19, "#ffffff", 600)
    vals = [float(report[key]["seconds" if i == 0 else "estimated_usd"]) for key in ["solo", "sky"]]
    for z, (value, col, label) in enumerate(
        zip(vals, [gold, mint], ["Astra Persistent", "Astra Medium + 8 Sky"])
    ):
        k = y + 22 + 37 * z
        text(44, k + 15, label, 16)
        rect(255, k, 590, 19, line)
        rect(255, k, 590 * value / max(vals), 19, col)
        text(
            995,
            k + 16,
            (f"{value:.2f} с" if i == 0 else f"${value:.5f}").replace(".", ","),
            18,
            col,
            600,
            "end",
        )
text(44, 445, "Запросы восьми воркеров", 19, "#ffffff", 600)
text(995, 445, "Секунды от запуска оркестратора", 15, muted, 400, "end")
workers = ev["sky"]["jobs"]
end = max(j["end"] for j in workers)
scale = 700 / end
for i, j in enumerate(sorted(workers, key=lambda r: r["end"])):
    y = 468 + i * 31
    text(44, y + 14, j["job"], 16)
    rect(215, y, 700, 17, line)
    rect(215 + j["start"] * scale, y, (j["end"] - j["start"]) * scale, 17, "#315270")
    for c in data["sky"]["usage"]:
        if c.get("job") == j["job"] and c.get("end"):
            rect(215 + c["start"] * scale, y, (c["end"] - c["start"]) * scale, 17, blue, 2)
    text(995, y + 14, f"{j['end']:.1f} с".replace(".", ","), 15, muted, 400, "end")
text(
    44,
    750,
    (
        "Восемь одновременных запросов к модели в течение %.2f с."
        % ev["sky"]["model_overlap"]["all_eight_s"]
    ).replace(".", ",", 1),
    17,
    blue,
    600,
)
text(
    44,
    791,
    "Синтетический проект. Расход включает родителей и все попытки воркеров. Подготовка стенда отдельно.",
    15,
    muted,
)
s.append("</svg>")
(p / "dispatch48.svg").write_text("\n".join(s))
