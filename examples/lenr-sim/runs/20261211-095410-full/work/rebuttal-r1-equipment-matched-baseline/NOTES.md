# LENR calorimetry simulator: what it is and is not

The LENR problem ([../lenr-mfmp.yaml](../lenr-mfmp.yaml)) is seeds-only: its baseline is a body
of physical experiments, so nothing past the seeds stage can run on it. This problem makes the
part of it that *can* be computed runnable: **does an experiment design and its analysis tell a
real excess-heat effect from the artefacts MFMP's measurements are criticised for?**

It is a toy model. Its magnitudes are rough, chosen to resemble a ~48 W Celani-wire cell (a few
per cent apparent excess, systematics of the same size). It says nothing about whether LENR is
real. A design that does well here is one that would *also* expose an artefact, which is what the
LENR problem's rules ask of every idea.

## What is hidden in each scenario (sim.py)

| Truth or artefact | Model | Objection it stands for (seeds run limitation) |
|---|---|---|
| real effect | 0.3–3 W on a treated wire, only in H2, only above a trigger power of 32–58 W, on/off with a 40–100 % duty cycle; absent in half the scenarios | no identified trigger (L6) |
| gas conduction | cell conductance rises 10–20 % from vacuum to H2, differently per cell | control not matched, H2 conducts ~10x Ar (L2) |
| wire mismatch | each physical wire shifts its cell's conductance ~2 % | control not matched (L2) |
| triac drive | meter-1 RMS error ~3 %, power-dependent, plus ~4 % per unit hydrogen loading | input-power measurement fragile (L3) |
| ambient | diurnal and random-walk room temperature leaking into each cell | long-run drift (L12) |
| thermocouples | isoperibolic gain drifts in H2 | long-run drift (L12) |
| chemistry | hydrogen uptake/release enthalpy (3–12 kJ per wire), and one-off oxide reduction on treated wires (5–40 kJ over 12–72 h) | chemical energy not bounded (L5) |
| settling | 0.75 h (isoperibolic) or 0.3 h (Seebeck) lag after any change | |

The analysis choices (best window, 3 sigma) are the baseline's, not the simulator's: they stand
for the lack of a pre-registered analysis (L11).

## What the experimenter can buy and do

See `sim.COSTS` and `sim.info()`: isoperibolic or Seebeck-envelope cells, triac or DC drive, a
second independent meter, quartz-sealed reference heaters for in-situ calibration; gases H2, He,
Ar or vacuum per cell; wires `treated`, `treated2`, `untreated`, `cu`; up to 60 W per cell;
$25,000 and 120 days per scenario. Epochs are chosen one at a time, so adaptive and randomised
designs are possible.

## Not modelled

Independent replication across labs, deuterium, radiation and nuclear products, high-temperature
(Parkhomov-style) reactors and emissivity, and any physics of a real effect beyond "a little
extra heat under some conditions". Ideas that rest on those (the ash ledger, the round-robin,
the chip screen) can only be tested here through their calorimetry and statistics.

## Sanity check

A hand-written design (Seebeck, DC, two meters, H2/He pairs at two power levels against the
untreated control, claim at 5 sigma) scored decisive_score 0.67 on the full set with no false
positives, against the baseline's -2.21. So the benchmark rewards care and has headroom. That
design is deliberately not in the repo.
