"""정답지로 A(답변석 단독) vs B(패널+판정) 비교 채점.

python -m jochana.eval [gold.tsv] [--workers 6]
"""
import argparse
import csv
import json
import math
import pathlib
import re
import time
from concurrent.futures import ThreadPoolExecutor

from . import panel, retrieve

GOLD_STATUS = {"단일": "확정", "변경": "변경됨", "취소": "취소됨", "미확정": "미확정", "근거 없음": "문서에 없음"}


def _n(s):
    return re.sub(r"\s+", "", str(s or ""))


def score(gold: dict, status, owner, due) -> dict:
    want = GOLD_STATUS.get(gold["type"], "확정")
    # 확정과 변경됨은 같은 값이면 둘 다 맞은 것으로 본다(값이 핵심)
    st_ok = status == want or ({status, want} <= {"확정", "변경됨"})
    val_ok = True
    if want in ("확정", "변경됨"):
        val_ok = _n(owner) == _n(gold["owner"]) and _n(due) == _n(gold["due"])
    correct = st_ok and val_ok
    # 환각: 틀렸는데 확정적으로 값을 내놓음(보류·문서에 없음은 환각 아님)
    halluc = (not correct) and status not in ("보류", "문서에 없음", "미확정") and bool(owner or due)
    return {"correct": correct, "halluc": halluc}


def one(g: dict) -> dict:
    t = time.time()
    ev = retrieve.lite(g["question"])
    r = panel.run(g["question"], ev)
    a, v = r["answer"], r["verdict"]
    A = score(g, a.get("status"), a.get("owner"), a.get("due"))
    B = score(g, v.get("status"), v.get("owner"), v.get("due"))
    return {"id": g["id"], "type": g["type"], "q": g["question"], "A": A, "B": B,
            "A_out": [a.get("status"), a.get("owner"), a.get("due")],
            "B_out": [v.get("status"), v.get("owner"), v.get("due")],
            "gold": [GOLD_STATUS.get(g["type"]), g["owner"], g["due"]], "sec": round(time.time() - t, 1)}


def sign_test(wins: int, losses: int) -> float:
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n * 2
    return min(1.0, p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("gold", nargs="?", default="eval/gold.tsv")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--out", default="results/eval.json")
    args = ap.parse_args()
    gold = list(csv.DictReader(open(args.gold, encoding="utf-8"), delimiter="\t"))
    with ThreadPoolExecutor(args.workers) as ex:
        rows = list(ex.map(one, gold))
    n = len(rows)
    summ = {}
    for k in ("A", "B"):
        summ[k] = {"correct": sum(r[k]["correct"] for r in rows), "halluc": sum(r[k]["halluc"] for r in rows)}
    wins = sum(r["B"]["correct"] and not r["A"]["correct"] for r in rows)
    losses = sum(r["A"]["correct"] and not r["B"]["correct"] for r in rows)
    summ.update({"n": n, "B_wins": wins, "B_losses": losses, "sign_p": round(sign_test(wins, losses), 4)})
    pathlib.Path(args.out).parent.mkdir(exist_ok=True)
    json.dump({"summary": summ, "rows": rows}, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for r in rows:
        mark = lambda x: "O" if x["correct"] else ("H" if x["halluc"] else "X")
        print(f"{r['id']} {r['type']:<5} A={mark(r['A'])} B={mark(r['B'])} A={r['A_out']} B={r['B_out']} gold={r['gold']}")
    print(json.dumps(summ, ensure_ascii=False))


if __name__ == "__main__":
    main()
