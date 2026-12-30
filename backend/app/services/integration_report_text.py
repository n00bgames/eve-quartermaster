"""Readable, Discord-safe text for scoped integration reports.

The integration API keeps ``format=json`` as the machine-readable contract,
but external Discord clients can request ``format=discord`` so they do not
have to print the public report envelope as raw JSON.
"""
import re


MAX_MESSAGE = 1850


def clean(value) -> str:
    """Escape Discord markdown and suppress accidental mentions."""
    value = re.sub(r"([*_`~|\\])", r"\\\1", str(value or ""))
    return value.replace("@", "@\u200b")[:500]


def _stamp(value) -> str:
    if not value:
        return "unknown"
    return str(value).replace("T", " ").replace("+00:00", " UTC").replace("Z", " UTC")[:25]


def _count(value):
    return f"{value:,}" if isinstance(value, int) else "unknown"


def fleet_lines(payload):
    """Bounded organization summary. Never include a private collection identifier."""
    fleet = payload["report"]["fleet"]
    coverage = fleet["coverage"]
    checked = sum(row["status"]=="checked" for row in coverage)
    lines = ["**Fleet intelligence · in development** — Use as an intelligence signal only.",
             f"180 days · {checked}/{len(coverage)} months checked"]
    if checked<len(coverage) or fleet["limited"]:
        lines.append("Partial evidence. Missing records can hide activity.")
    status = payload.get("refresh_policy",{}).get("fleet_status")
    if status=="pending":
        lines.append("Collection in progress. Run again later for updated figures.")
    elif status=="unavailable":
        lines.append("Collection unavailable. Showing cached evidence.")
    recent = fleet["windows"][-1]
    if recent["kills"] or recent["losses"]:
        lines.append(f'Last 30 days · {recent["kills"]:,} kills · {recent["losses"]:,} losses · {recent["engagements"]:,} estimated fights')
    lead = [c for c in fleet["compositions"] if c["counts"][-1]>=2 and c["name"] not in ("Mixed hulls","Unidentified")]
    if lead:
        lead.sort(key=lambda c:-c["counts"][-1])
        lines.append("Recent lead hulls · "+", ".join(clean(c["name"])[:50] for c in lead[:3]))
    return lines


def render(payload: dict, *, pdf_url: str | None = None) -> str:
    """Render a bounded summary without returning the underlying JSON payload."""
    report = payload.get("report") or {}
    target = report.get("target") or {}
    summary = report.get("summary") or {}
    profile = payload.get("profile") or {}
    profile_data = profile.get("data") or {}
    refresh = payload.get("refresh") or {}
    refresh_policy = payload.get("refresh_policy") or {}
    days = payload.get("days") or "selected"

    lines = [
        f"**EQM PUBLIC INTEL - {clean(target.get('name') or 'Unknown target')}**",
        f"Window: {clean(days)} days - {clean(target.get('kind') or 'unknown')} - EVE ID {clean(target.get('eve_id') or 'unknown')}",
        f"Evidence: {clean(payload.get('evidence_status') or 'unknown')}",
    ]

    if report.get("fleet"):
        lines.extend(fleet_lines(payload))
    if payload.get("evidence_status") == "uncollected":
        lines.append("Combat data has not been collected. Missing evidence is unknown, not zero activity.")
    else:
        lines.append(
            "Observed kills: " + _count(summary.get("kills"))
            + " - losses: " + _count(summary.get("losses"))
            + " - combat pilots: " + _count(summary.get("combat_pilots"))
        )

    member_count = profile_data.get("member_count")
    if target.get("kind") == "corporation":
        lines.append("Corporation members (public ESI): " + _count(member_count))
    if profile.get("stale"):
        lines.append("Public identity metadata is stale or unavailable.")

    if refresh.get("status"):
        imported = refresh.get("imported")
        failed = refresh.get("failed")
        refresh_line = f"Refresh: {clean(refresh.get('status'))}"
        if isinstance(imported, int) or isinstance(failed, int):
            refresh_line += f" - imported {_count(imported)} - failed {_count(failed)}"
        lines.append(refresh_line)
    for notice in (
        payload.get("notice"),
        refresh_policy.get("notice"),
        refresh.get("notice"),
        profile.get("notice"),
        report.get("name_resolution", {}).get("notice"),
    ):
        if notice and notice not in lines:
            lines.append(clean(notice))

    peaks = (report.get("activity_hours") or {}).get("peak_hours") or []
    if peaks:
        lines.append("Observed peak combat hours (UTC): " + ", ".join(
            f"{int(row.get('hour', 0)):02}:00 ({_count(row.get('killmails'))})" for row in peaks[:3]
        ))

    associates = report.get("associates") or []
    if associates:
        lines.append("Co-attacker observations: " + ", ".join(
            f"{clean(row.get('name'))} ({_count(row.get('kills'))})" for row in associates[:3]
        ))

    hulls = report.get("common_hulls") or []
    if hulls:
        lines.extend(f"- {clean(row.get('name'))}: {_count(row.get('appearances'))} appearances" for row in hulls[:4])

    systems = report.get("active_systems") or []
    if systems:
        lines.append("Active systems: " + ", ".join(
            f"{clean(row.get('name'))} ({_count(row.get('killmails'))})" for row in systems[:4]
        ))

    recent = report.get("recent_killmails") or []
    if recent:
        lines.append("Recent public killmails:")
        lines.extend(
            f"- {_stamp(row.get('time'))} - {clean(row.get('system_name'))} - "
            f"{clean(row.get('victim_name'))} / {clean(row.get('hull_name'))}"
            for row in recent[:3]
        )

    lines.append("Public killmail observations only; coverage is incomplete.")
    if pdf_url:
        lines.append(f"Full-featured PDF report: {pdf_url}")
    lines.append("Automatic mentions are disabled.")

    result = "\n".join(lines)
    if len(result) <= MAX_MESSAGE:
        return result
    suffix = "\nFull report details are available in the PDF and machine-readable API response."
    return result[: MAX_MESSAGE - len(suffix)] + suffix
