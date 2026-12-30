"""Run only on this trusted example. Never imported by the migration tool."""
import json
from pathlib import Path
import subprocess
from subtotal import subtotal
from total import total

here = Path(__file__).parent
cases = json.loads(subprocess.check_output(["node", "oracle.cjs"], cwd=here))
cases["subtotal"] = [[[p, q], subtotal(p, q)] for p in (0, 1, 359, 20000) for q in (0, 1, 10)]
cases["total"] = [[[g, s, f], total(g, s, f)] for g in (0, 5000, 200000)
                  for s in (0, 50, 24000) for f in (0, 350, 750)]
(here / "cases.json").write_text(json.dumps(cases, separators=(",", ":")) + "\n")
