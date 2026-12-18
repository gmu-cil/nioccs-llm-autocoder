#!/usr/bin/env python
"""Build the SYNTHETIC example files in examples/synthetic/.

Everything written here is made up: records are generated from the
hand-written scenarios below, with fictional employers. No real injury or
fatality record is copied, edited or paraphrased. Only the column names follow
the layouts the pipeline reads. NAICS and SOC 2018 codes are real codes from
the public classifications; the "reference" SOC code of each scenario is the
code a coder would be expected to assign, written by hand for this example.

Outputs:
    fatality_synthetic.csv        24 records in the fatality layout
    sir_synthetic.csv             24 records in the severe injury report layout
    fatality_reference_soc.csv    custom_id, reference_soc (made up, for scripts/score.py)
    sir_reference_soc.csv         custom_id, reference_soc

Run from the repository root:
    python examples/synthetic/make_synthetic_data.py
"""
import random
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
SEED = 2026

# (doing, what happened, single severe-injury narrative, NAICS choices, reference SOC 2018 code)
# A reference code of "" means the record is too vague to code.
SCENARIOS = [
    ("Removing old shingles from a house roof", "Slipped on the roof and fell about 18 feet to the driveway",
     "{W} was tearing off shingles on a two-story house when {p} slipped and fell to the driveway, fracturing a wrist.",
     ["238160"], "47-2181"),
    ("Cutting limbs from a tree with a chainsaw from a bucket truck", "A cut limb swung back and struck the worker",
     "{W} was trimming branches near a power line from a bucket truck when a limb swung back and struck {o} in the chest.",
     ["561730"], "37-3013"),
    ("Installing light fixtures in a new office building", "Contacted an energized circuit and received a shock",
     "{W} was wiring ceiling light fixtures when {p} touched an energized conductor and was hospitalized for an electrical burn.",
     ["238210"], "47-2111"),
    ("Driving a forklift loaded with pallets across the warehouse", "The forklift tipped over on a ramp",
     "{W} was driving a forklift down a loading ramp when the forklift tipped and pinned {ps} leg.",
     ["493110", "424410"], "53-7051"),
    ("Welding brackets onto a steel frame", "Molten slag fell into the worker's boot",
     "{W} was welding steel brackets when hot slag fell into {ps} boot, causing second-degree burns.",
     ["332312"], "51-4121"),
    ("Feeding sheet metal blanks into a punch press", "The press ram came down on the worker's hand",
     "{W} was feeding blanks into a punch press when the ram cycled and amputated a fingertip.",
     ["332119"], "51-4031"),
    ("Driving a tractor-trailer on an interstate highway", "The truck left the road and overturned",
     "{W} was driving a tractor-trailer when the rig drifted off the road and overturned; {p} was hospitalized.",
     ["484121"], "53-3032"),
    ("Helping a nursing-home resident move from bed to a wheelchair", "The resident fell against the worker",
     "{W} was transferring a resident from a bed to a wheelchair when the resident fell against {o}, injuring {ps} back.",
     ["623110"], "31-1131"),
    ("Cooking orders at the grill in a restaurant kitchen", "Grease from the fryer splashed onto the worker",
     "{W} was cooking at the grill when hot grease splashed from the fryer onto {ps} forearm.",
     ["722511"], "35-2014"),
    ("Mopping the floor of a school hallway", "Slipped on the wet floor and fell",
     "{W} was mopping a school hallway when {p} slipped on the wet floor and fractured a hip.",
     ["611110"], "37-2011"),
    ("Carrying boxes from a delivery truck into the stockroom", "Tripped over a pallet and fell",
     "{W} was unloading boxes from a delivery truck when {p} tripped over a pallet and broke an ankle.",
     ["452319", "493110"], "53-7062"),
    ("Walking across the parking lot", "Slipped on ice and fell",
     "{W} was walking across the parking lot when {p} slipped on ice and fell.",
     ["551114"], ""),
]
WORKERS = [("an employee", "he", "him", "his"), ("a worker", "she", "her", "her"),
           ("an employee", "she", "her", "her"), ("a crew member", "he", "him", "his")]
NAME_A = ["Pinecrest", "Larkmoor", "Quillfield", "Brambleton", "Ostrander", "Velmont", "Corvane", "Duskwater"]
NAME_B = ["Services", "Builders", "Logistics", "Works", "Group", "Holdings"]


def main():
    rng = random.Random(SEED)
    fat, sir, fat_ref, sir_ref = [], [], [], []
    for k in range(24):
        doing, happened, narr, naics, soc = SCENARIOS[k % len(SCENARIOS)]
        who, p, o, ps = rng.choice(WORKERS)
        employer = f"{rng.choice(NAME_A)} {rng.choice(NAME_B)} LLC"
        code = rng.choice(naics)
        fat.append({"Insp #": str(9100000 + k), "Event Date": f"{rng.randint(1, 12)}/{rng.randint(1, 28)}/{rng.randint(2018, 2024)}",
                    "Estab Name/DBA": employer, "Insp Site NAICS": code,
                    "What was the employee doing just before the incident occurred?": doing,
                    "What happened?": happened})
        sir.append({"ID": str(9200000000 + k), "EventDate": f"{rng.randint(1, 12)}/{rng.randint(1, 28)}/{rng.randint(2018, 2024)}",
                    "Employer": employer, "Primary NAICS": code,
                    "Final Narrative": narr.format(W=who[0].upper() + who[1:], p=p, o=o, ps=ps)})
        fat_ref.append({"custom_id": f"fatality-{k}", "reference_soc": soc})
        sir_ref.append({"custom_id": f"sir-{k}", "reference_soc": soc})
    pd.DataFrame(fat).to_csv(HERE / "fatality_synthetic.csv", index=False)
    pd.DataFrame(sir).to_csv(HERE / "sir_synthetic.csv", index=False)
    pd.DataFrame(fat_ref).to_csv(HERE / "fatality_reference_soc.csv", index=False)
    pd.DataFrame(sir_ref).to_csv(HERE / "sir_reference_soc.csv", index=False)
    print("wrote 24 fatality and 24 severe injury synthetic records with reference codes")


if __name__ == "__main__":
    main()
