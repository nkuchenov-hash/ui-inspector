"""Shared result validation and release decisions."""

STATUSES = ("PASS", "FAIL", "REVIEW", "NOT TESTED", "N/A")
SUCCESS = "AUTOMATED CHECKS PASS — review pending"


def result(rule_id, status, message, evidence="", scope="repository", severity="required"):
    if status not in STATUSES:
        raise ValueError(f"Unknown check status: {status}")
    if not evidence.strip() and status in ("PASS", "FAIL", "N/A"):
        status = "NOT TESTED"
        message = f"{message} (evidence missing)"
    return dict(id=rule_id, status=status, message=message, evidence=evidence,
                scope=scope, severity=severity)


def release_gate(rows, required_ids):
    by_id = {}
    for row in rows:
        by_id.setdefault(row["id"], []).append(row)
    for rule_id in dict.fromkeys(required_ids):
        if rule_id not in by_id:
            missing = result(rule_id, "NOT TESTED", "Release policy requires this check.")
            rows.append(missing)
            by_id[rule_id] = [missing]
    mandatory = [row for row in rows
                 if row["severity"] in ("required", "critical") or row["id"] in required_ids]
    blocking = [row for row in mandatory if row["status"] == "FAIL"]
    incomplete = [row for row in mandatory if row["status"] in ("REVIEW", "NOT TESTED")]
    verdict = "BLOCK" if blocking else "INCOMPLETE" if incomplete or not mandatory else SUCCESS
    return verdict, {"required_ids": required_ids, "blocking": blocking, "incomplete": incomplete}
