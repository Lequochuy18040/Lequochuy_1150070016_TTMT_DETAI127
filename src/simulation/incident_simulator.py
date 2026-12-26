"""Represent incident effects with metadata only; never modify data or repositories."""
import random

SCENARIOS=("S0","S1","S2","S3","S4")

def incident_metadata(scenario, names, seed=127):
    if scenario not in SCENARIOS:raise ValueError("Unknown scenario")
    names=sorted(names); chosen=[]
    if scenario in ("S1","S2"):
        chosen=sorted(random.Random(seed).sample(names,round(len(names)*0.30)))
    return {"scenario":scenario,"simulated_unavailable":chosen if scenario=="S1" else [],"simulated_corrupt":chosen if scenario=="S2" else [],"invalid_snapshot":"T2" if scenario=="S3" else None,"normal_repository_available":scenario!="S4","representation":"metadata_only"}
