from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar


ROOT = Path(__file__).resolve().parent
REIFE = 8
ALTER = 1
LERNWOCHEN = 52
TESTWOCHEN = 104


def wochenmatrix():
    daten = pd.read_csv(ROOT / "daten/meldungen.csv", parse_dates=["beginn"])
    letzte_meldung = (daten.beginn + pd.to_timedelta(7 * daten.verzug, unit="D")).max()
    matrix = daten.pivot(index="beginn", columns="verzug", values="meldungen")
    wochen = pd.date_range(daten.beginn.min(), daten.beginn.max(), freq="W-MON")
    matrix = matrix.reindex(index=wochen, columns=range(REIFE + 1)).fillna(0)
    return matrix, letzte_meldung


def anteile(histogramm):
    # meldechance je woche konstant, bedingt auf eingang bis woche 8
    wochen = np.arange(REIFE + 1)

    def verteilung(rate):
        gewichte = np.exp(-rate * wochen)
        return gewichte / gewichte.sum()

    def verlust(rate):
        return -histogramm @ np.log(verteilung(rate))

    fit = minimize_scalar(verlust, bounds=(0, 5), method="bounded")
    empirisch = histogramm[:ALTER + 1].sum() / histogramm.sum()
    return empirisch, verteilung(fit.x)[:ALTER + 1].sum()


def ruecktest(matrix, letzte_meldung):
    letzte_reife_woche = letzte_meldung - pd.Timedelta(weeks=REIFE)
    test = matrix.loc[:letzte_reife_woche].tail(TESTWOCHEN)
    zeilen = []
    for woche, meldungen in test.iterrows():
        stichtag = woche + pd.Timedelta(weeks=ALTER)
        # nur jahrgänge, die am stichtag schon acht wochen alt waren
        historie = matrix.loc[:stichtag - pd.Timedelta(weeks=REIFE)].tail(LERNWOCHEN)
        if len(historie) != LERNWOCHEN or historie.to_numpy().sum() == 0:
            raise ValueError(f"Zu wenig Referenzdaten für {woche.date()}")
        empirisch, konstant = anteile(historie.sum().to_numpy())
        if empirisch == 0:
            raise ValueError(f"Keine frühen Meldungen im Lernfenster vor {woche.date()}")
        roh = meldungen.iloc[:ALTER + 1].sum()
        zeilen.append((woche, stichtag, roh, roh / konstant, roh / empirisch, meldungen.sum()))
    return pd.DataFrame(zeilen, columns=["beginn", "stichtag", "roh", "konstant", "empirisch", "ziel"])


def bewerten(test):
    fehler = test[["roh", "konstant", "empirisch"]].sub(test.ziel, axis=0)
    return pd.DataFrame({"mae": fehler.abs().mean(), "bias": fehler.mean()})


def grafik(test, ziel):
    fig, ax = plt.subplots(2, 1, figsize=(10, 6), height_ratios=[2.5, 1], sharex=True)
    fig.patch.set_facecolor("#faf8f3")
    for a in ax:
        a.set_facecolor("#faf8f3")
        a.spines[["right", "top", "left"]].set_visible(False)
        a.grid(axis="y", alpha=.2)
    ax[0].plot(test.beginn, test.ziel, color="#243b43", label="Stand nach 8 Wochen", lw=2)
    ax[0].plot(test.beginn, test.konstant, color="#b65331", label="Konstante Meldechance", lw=1.6)
    ax[0].plot(test.beginn, test.roh, color="#678f95", label="Früher Meldestand", lw=1.2)
    ax[0].legend(frameon=False, loc="upper left")
    ax[0].set_ylabel("Meldungen je Woche")
    ax[1].axhline(0, color="#243b43", lw=1)
    ax[1].bar(test.beginn, test.konstant - test.ziel, width=5, color="#b65331")
    ax[1].set_ylabel("Korrektur minus\n8-Wochen-Stand")
    ax[1].set_xlabel("Woche des Symptombeginns")
    fig.suptitle("Dengue in Puerto Rico · Was fehlt im frühen Meldestand?", x=.085,
                 ha="left", fontsize=17, fontfamily="DejaVu Serif")
    fig.text(.085, .015, "Daten: CDC Division of Vector-Borne Diseases / NobBS", fontsize=9)
    fig.subplots_adjust(left=.09, right=.97, top=.88, bottom=.15, hspace=.17)
    fig.savefig(ziel, dpi=150)
    plt.close(fig)


def main():
    matrix, ende = wochenmatrix()
    test = ruecktest(matrix, ende)
    scores = bewerten(test)
    out = ROOT / "ergebnisse"
    out.mkdir(exist_ok=True)
    test.to_csv(out / "ruecktest.csv", index=False, float_format="%.4f")
    scores.to_csv(out / "fehler.csv", index_label="modell", float_format="%.4f")
    grafik(test, out / "meldeverzug.png")
    print(test.beginn.min().date(), test.beginn.max().date(), len(test))
    print(scores.round(2))


if __name__ == "__main__":
    main()
