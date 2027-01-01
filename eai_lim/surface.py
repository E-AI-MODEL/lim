"""Blind replay of manually observed controls. Never asserts runtime evidence."""
import json
import sys
from project_alignment import satisfies, aggregate

RULES = ("edit", "restore", "internal_effect")


def assess(row, *, contract=None):
    # Reported UI states only. A null is never a negative observation.
    def check(keys, same):
        values = [row.get(k) for k in keys]
        if not all(isinstance(v, str) and v.strip() for v in values):
            return "unknown"
        ok = satisfies(values[1], {"operator":"equals" if same else "not_equals",
                                    "expected":values[0]})
        return "met" if ok else "not_met"

    edit = check(("initial","changed"),False)
    restore = check(("initial","restored"),True) if edit=="met" else "unknown"
    states = dict(zip(RULES, (edit,restore,"unknown")))
    result = aggregate([({"required":True},{"state":v}) for v in states.values()])
    from .route import evaluate
    result["route_check"] = evaluate(contract, row)
    return {"scope":"reported_ui_only","criteria":states,"summary":result}


if __name__ == "__main__":
    for line in sys.stdin:
        print(json.dumps(assess(json.loads(line)),sort_keys=True))
