"""Generate the original Dispatch48 modules and reference examples. Only run on this trusted fixture."""

import ast
import json
import random
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

here = Path(__file__).resolve().parent
src = here / "fixture"
sys.path.insert(0, str(here.parents[1]))
from bloodsky import plan

domains = dict(
    km=(0, 1600),
    kg=(1, 500),
    zone=(0, 2),
    rush=(0, 1),
    pieces=(1, 100),
    fragile=(0, 1),
    hour=(0, 23),
    value=(0, 1000000),
    tier=(0, 2),
    days=(0, 90),
    cold=(0, 1),
    amount=(0, 300000),
    orders=(0, 450),
    freight=(0, 100000),
    hours=(0, 144),
    attempts=(1, 7),
    locker=(0, 1),
    index=(60, 330),
    green=(0, 1),
    length=(1, 120),
    width=(1, 110),
    height=(1, 100),
    stops=(0, 12),
    remote=(0, 1),
    minutes=(0, 8000),
    weight=(0, 1000),
    carbon=(0, 800000),
    price=(0, 1800),
    balance=(-50000, 50000),
    refund=(0, 300000),
    deposit=(0, 300000),
    headcount=(1, 20),
    share=(0, 100),
    slot=(0, 19),
    tariff=(0, 2800),
    returned=(0, 100),
)
remote = dict(
    linehaul=20000,
    sorting=12000,
    cover=9600,
    storage=55000,
    rebate=10000,
    delay_credit=8000,
    redelivery=3100,
    fuel=20000,
)
modules = [
    (
        "volume_kg",
        "length width height",
        "cube = length * width * height; rounded = (cube + 4999) // 5000; return 1 if rounded < 1 else rounded",
    ),
    (
        "billing_kg",
        "length width height kg",
        "volume = volume_kg(length, width, height); heavier = volume if volume > kg else kg; return 500 if heavier > 500 else heavier",
    ),
    (
        "pallets",
        "kg pieces",
        "by_weight = (kg + 119) // 120; by_count = (pieces + 17) // 18; return by_weight if by_weight > by_count else by_count",
    ),
    (
        "zone_for",
        "km remote",
        "band = 0 if km < 80 else (1 if km < 450 else 2); return 2 if remote == 1 else band",
    ),
    (
        "road_minutes",
        "km zone stops",
        "speed = 48 if zone == 0 else (71 if zone == 1 else 58); driving = (km * 60 + speed - 1) // speed; breaks = driving // 270; return driving + breaks * 45 + stops * 12",
    ),
    (
        "dock_minutes",
        "kg pieces fragile",
        "loads = pallets(kg, pieces); scan = 3 if fragile == 1 else 1; return 17 + loads * 9 + pieces * scan",
    ),
    (
        "eta_minutes",
        "km remote stops kg pieces fragile",
        "area = zone_for(km, remote); trip = road_minutes(km, area, stops); dock = dock_minutes(kg, pieces, fragile); return trip + dock",
    ),
    (
        "arrival_day",
        "hour km remote stops kg pieces fragile",
        "elapsed = eta_minutes(km, remote, stops, kg, pieces, fragile); clock = hour * 60 + elapsed; return clock // 1440",
    ),
    (
        "arrival_hour",
        "hour km remote stops kg pieces fragile",
        "elapsed = eta_minutes(km, remote, stops, kg, pieces, fragile); clock = hour * 60 + elapsed; return (clock // 60) % 24",
    ),
    (
        "base_quote",
        "km kg remote rush",
        "area = zone_for(km, remote); transport = linehaul(km, kg, area, rush); toll = 145 if remote == 1 else 0; return transport + toll",
    ),
    (
        "size_quote",
        "km kg remote rush length width height",
        "billable = billing_kg(length, width, height, kg); base = base_quote(km, billable, remote, rush); extra = 215 if length > 100 else 0; return base + extra",
    ),
    (
        "fuel_quote",
        "km kg remote rush index green",
        "base = base_quote(km, kg, remote, rush); extra = fuel(index, base, km, green); return base + extra",
    ),
    (
        "labor",
        "minutes headcount rush",
        "blocks = (minutes + 14) // 15; rate = 72 if rush == 1 else 51; return blocks * rate * headcount",
    ),
    (
        "handling",
        "pieces kg fragile hour",
        "sorted_cost = sorting(pieces, kg, fragile, hour); time_used = dock_minutes(kg, pieces, fragile); work = labor(time_used, 1, 0); return sorted_cost + work",
    ),
    (
        "cold_chain",
        "days pieces tier cold kg",
        "rent = storage(days, pieces, tier, cold); containers = pallets(kg, pieces); coolant = containers * 175 if cold == 1 else 0; return rent + coolant",
    ),
    (
        "hub_quote",
        "pieces kg fragile hour days tier cold",
        "processing = handling(pieces, kg, fragile, hour); rent = cold_chain(days, pieces, tier, cold, kg); return processing + rent",
    ),
    (
        "risk_quote",
        "value km remote fragile tier",
        "area = zone_for(km, remote); premium = cover(value, area, fragile, tier); stamp = 0 if premium == 0 else 31; return premium + stamp",
    ),
    (
        "retry_quote",
        "attempts km remote locker",
        "area = zone_for(km, remote); fee = redelivery(attempts, km, area, locker); notice = 0 if attempts == 1 else 19; return fee + notice",
    ),
    (
        "claim",
        "km kg remote rush hours",
        "area = zone_for(km, remote); cost = base_quote(km, kg, remote, rush); return delay_credit(cost, hours, rush, area)",
    ),
    (
        "service_total",
        "km kg remote rush index green hours",
        "quoted = fuel_quote(km, kg, remote, rush, index, green); compensation = claim(km, kg, remote, rush, hours); net = quoted - compensation; return 0 if net < 0 else net",
    ),
    (
        "clamp_amount",
        "amount",
        "low = 0 if amount < 0 else amount; return 300000 if low > 300000 else low",
    ),
    (
        "member_net",
        "amount tier orders rush",
        "saving = rebate(amount, tier, orders, rush); net = amount - saving; return 0 if net < 0 else net",
    ),
    ("tax_due", "amount tariff", "numerator = amount * tariff; return (numerator + 5000) // 10000"),
    (
        "invoiced",
        "amount tariff tier orders rush",
        "base = member_net(amount, tier, orders, rush); tax = tax_due(base, tariff); return base + tax",
    ),
    (
        "route_invoice",
        "km kg remote rush index green tier orders",
        "quote = fuel_quote(km, kg, remote, rush, index, green); cost = invoiced(quote, 1850, tier, orders, rush); return cost",
    ),
    (
        "hub_invoice",
        "pieces kg fragile hour days tier cold orders",
        "full = hub_quote(pieces, kg, fragile, hour, days, tier, cold); return invoiced(full, 1200, tier, orders, 0)",
    ),
    (
        "cod_deposit",
        "value tier remote",
        "rate = 12 if tier == 2 else (20 if tier == 1 else 25); percent = rate + remote * 5; required = (value * percent + 99) // 100; return 150000 if required > 150000 else required",
    ),
    (
        "open_amount",
        "amount deposit refund",
        "net = amount - refund; due = net - deposit; return 0 if due < 0 else due",
    ),
    (
        "cashback",
        "amount deposit refund",
        "covered = deposit + refund; extra = covered - amount; return 0 if extra < 0 else extra",
    ),
    (
        "return_credit",
        "amount pieces returned",
        "qty = pieces if returned > pieces else returned; share_due = amount * qty // pieces; fee = 75 if qty > 0 else 0; return 0 if share_due < fee else share_due - fee",
    ),
    (
        "residual",
        "amount pieces returned deposit",
        "credit = return_credit(amount, pieces, returned); due = open_amount(amount, deposit, credit); over = cashback(amount, deposit, credit); return due - over",
    ),
    (
        "split_bill",
        "amount headcount slot",
        "base = amount // headcount; tail = amount % headcount; bonus = 1 if slot < tail else 0; return 0 if slot >= headcount else base + bonus",
    ),
    (
        "commission",
        "amount share",
        "gross = (amount * share + 50) // 100; cap = 30000 if amount > 150000 else 15000; return cap if gross > cap else gross",
    ),
    (
        "driver_pay",
        "km kg remote rush index green share",
        "order = fuel_quote(km, kg, remote, rush, index, green); fee = commission(order, share); return order - fee",
    ),
    (
        "crew_pay",
        "km kg remote rush index green headcount slot",
        "pool = driver_pay(km, kg, remote, rush, index, green, 14); return split_bill(pool, headcount, slot)",
    ),
    (
        "emissions",
        "km kg green",
        "factor = 47 if green == 1 else 152; load = (kg * 23 + 49) // 50; return km * (factor + load)",
    ),
    (
        "carbon_fee",
        "carbon price",
        "blocks = (carbon + 999) // 1000; return (blocks * price + 99) // 100",
    ),
    (
        "eco_quote",
        "km kg remote rush index green price",
        "cost = fuel_quote(km, kg, remote, rush, index, green); grams = emissions(km, kg, green); offset = carbon_fee(grams, price); return cost + offset",
    ),
    (
        "green_saving",
        "km kg remote rush index price",
        "diesel = eco_quote(km, kg, remote, rush, index, 0, price); clean = eco_quote(km, kg, remote, rush, index, 1, price); return diesel - clean",
    ),
    (
        "settlement",
        "km kg remote rush tier orders hours attempts",
        "billed = route_invoice(km, kg, remote, rush, 148, 0, tier, orders); credit = claim(km, kg, remote, rush, hours); retry = retry_quote(attempts, km, remote, 0); return billed + retry - credit",
    ),
]
jobs = []
for k, hi in remote.items():
    text = (src / (k + ".js")).read_text()
    params = re.search(r"function \w+\((.*?)\)", text)[1].split(", ")
    jobs.append(dict(id=k, file=k + ".js", args={p: domains[p] for p in params}, returns=[0, hi]))
for k, params, body in modules:
    args = params.split()
    text = (
        "def "
        + k
        + "("
        + ", ".join(a + ": int" for a in args)
        + ") -> int:\n    "
        + body.replace("; ", "\n    ")
        + "\n"
    )
    (src / (k + ".py")).write_text(text)
    deps = list(
        dict.fromkeys(n.func.id for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Call))
    )
    jobs.append(dict(id=k, file=k + ".py", args={p: domains[p] for p in args}, deps=deps))
assert len(jobs) == 48
(src / "bloodsky.json").write_text(json.dumps({"jobs": jobs}, indent=2) + "\n")
# Run the actual eight JS originals in a persistent Node process.
javascript = (
    "\n".join((src / j["file"]).read_text() for j in jobs[:8])
    + """
const methods={"""
    + ",".join(remote)
    + """};
require('node:readline').createInterface({input:process.stdin}).on('line', line=>{
 const [key,args]=JSON.parse(line);
 const value=methods[key](...args);
 if (!Number.isSafeInteger(value)) throw Error(key);
 console.log(value);
});
"""
)
node = subprocess.Popen(
    ["node", "-e", javascript], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
)


@lru_cache(None)
def original(key, *args):
    print(json.dumps([key, args]), file=node.stdin, flush=True)
    return int(node.stdout.readline())


env = {key: (lambda *a, k=key: original(k, *a)) for key in remote}
for j in jobs[8:]:
    exec((src / j["file"]).read_text(), env)
rng = random.Random(30122026)
edge = [
    1,
    2,
    3,
    4,
    5,
    6,
    7,
    8,
    11,
    12,
    13,
    14,
    15,
    16,
    17,
    18,
    19,
    20,
    21,
    22,
    23,
    24,
    25,
    26,
    31,
    32,
    33,
    38,
    47,
    48,
    49,
    50,
    51,
    74,
    75,
    76,
    79,
    80,
    81,
    94,
    95,
    96,
    99,
    100,
    101,
    114,
    115,
    116,
    154,
    155,
    156,
    199,
    200,
    201,
    224,
    225,
    226,
    249,
    250,
    251,
    449,
    450,
    451,
    499,
    500,
    501,
    599,
    600,
    601,
    749,
    750,
    751,
    3999,
    4000,
    4001,
    14999,
    15000,
    15001,
    74999,
    75000,
    75001,
    79999,
    80000,
    80001,
    89999,
    90000,
    90001,
]
visible = {}
hidden = {}
for j in jobs:
    key = j["id"]
    bounds = list(j["args"].values())
    pts = {}

    def add(args):
        if tuple(args) not in pts:
            pts[tuple(args)] = env[key](*args)

    add([lo for lo, hi in bounds])
    add([hi for lo, hi in bounds])
    add([(lo + hi) // 2 for lo, hi in bounds])
    while len(pts) < 69:
        add(
            [
                rng.choice([x for x in edge if lo <= x <= hi])
                if rng.random() < 0.54
                else rng.randint(lo, hi)
                for lo, hi in bounds
            ]
        )
    visible[key] = list(pts.items())[:5]
    hidden[key] = list(pts.items())[5:]
node.stdin.close()
assert node.wait() == 0
(src / "cases.json").write_text(json.dumps(visible, separators=(",", ":")) + "\n")
(here / "local/hidden.json").write_text(json.dumps(hidden, separators=(",", ":")) + "\n")
parsed = plan.parse(src)
print(len(parsed), [k for k, j in parsed.items() if not j["local"]])
print([(k, j["obligations"]) for k, j in parsed.items() if j.get("obligations")])
