# Agent instructions — dog-walk-potty-machines

Personal hobby and learning project developed with assistance from AI tools. All OpenSCAD models, Home-Fit/odor scorecards, and Godot simulations are concept studies (`simulation_only: true`), not fabricated machines or veterinary/pet-tested products.

## Do not

- Claim any design was fabricated, physically safety-tested, or approved for unsupervised use with live dogs.
- Add currency/pricing claims (`$`, `USD`, `EUR`, `GBP`) or host filesystem paths (`/workspace/`, `/home/`) into tracked machine profiles, scorecards, or docs.
- Claim physical sensor, odor-ppm, force-limiter, or washdown numbers were measured on hardware (`unmeasured` on hardware until real bench testing exists).
- Modify sibling repositories while working here.

## Verification before committing

```bash
PYTHONPATH=src python3 -m unittest discover -s tests/unit -v
PYTHONPATH=src python3 -m dog_machines.ledger --check
PYTHONPATH=src python3 -m dog_machines.home_fit --check
PYTHONPATH=src python3 -m unittest discover -s tests/cad -v
```
