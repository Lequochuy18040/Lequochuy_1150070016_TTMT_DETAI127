"""Catalog verified snapshot metadata and enforce logical chronology."""
from dataclasses import dataclass
from pathlib import Path

TIMES={"T0":0,"T1":60,"T2":90}
INCIDENT_MINUTE=120

@dataclass(frozen=True)
class Snapshot:
    strategy: str
    version: str
    snapshot_id: str
    repository: str
    manifest: Path
    source_bytes: int
    backup_seconds: float
    verified: bool
    @property
    def logical_minute(self):return TIMES[self.version]

def choose_snapshot(snapshots, scenario):
    eligible=[s for s in snapshots if s.verified and s.logical_minute<=INCIDENT_MINUTE]
    if scenario=="S3":eligible=[s for s in eligible if s.version!="T2"]
    if scenario=="S4":eligible=[s for s in eligible if s.strategy=="immutable"]
    return max(eligible,key=lambda s:s.logical_minute,default=None)


def save_catalog(path, catalogs):
    import csv
    fields=["strategy","version","logical_minute","incident_minute","snapshot_id","repository","manifest","source_bytes","backup_seconds","verified"]
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
        for strategy in sorted(catalogs):
            for item in sorted(catalogs[strategy],key=lambda s:s.logical_minute):
                writer.writerow({"strategy":item.strategy,"version":item.version,"logical_minute":item.logical_minute,"incident_minute":INCIDENT_MINUTE,"snapshot_id":item.snapshot_id,"repository":item.repository,"manifest":str(item.manifest),"source_bytes":item.source_bytes,"backup_seconds":item.backup_seconds,"verified":item.verified})
