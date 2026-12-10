"""Aufruf: python aufbereiten.py NobBS_1.1.1.tar.gz (benötigt rdata==1.1.0)."""
from io import BytesIO
from pathlib import Path
import sys
import tarfile

import pandas as pd
import rdata


with tarfile.open(sys.argv[1]) as paket:
    with paket.extractfile("NobBS/data/denguedat.RData") as quelle:
        daten = rdata.read_rda(BytesIO(quelle.read()))["denguedat"]

# rdata liefert die R-datumswerte als tage seit 1970
beginn = pd.to_datetime(daten.onset_week, unit="D")
verzug = (daten.report_week - daten.onset_week) / 7
if not ((verzug >= 0) & (verzug % 1 == 0)).all():
    raise ValueError("Unerwarteter Meldeverzug")
wochen = pd.DataFrame({"beginn": beginn, "verzug": verzug.astype(int)})
tabelle = wochen.value_counts(sort=False).rename("meldungen").reset_index()
tabelle.sort_values(["beginn", "verzug"]).to_csv(
    Path(__file__).with_name("meldungen.csv"), index=False
)
