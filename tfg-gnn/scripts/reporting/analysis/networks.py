"""Agrupación de la topología y clasificación de activos del escenario."""

from __future__ import annotations

from scripts.common.network_scope import load_enterprise_context

from scripts.reporting.analysis.formatting import as_int, clean_text, human_bytes


def build_subnet_groups_from_context() -> list[dict]:
    colors = {
        "intranet": "#FACC15",
        "dmz": "#A855F7",
        "external_internet": "#94A3B8",
        "internet": "#94A3B8",
    }
    descriptions = {
        "intranet": "Red interna de la empresa.",
        "dmz": "Zona desmilitarizada con servicios publicados.",
        "external_internet": "Red externa observada del escenario.",
        "internet": "Red externa observada del escenario.",
    }
    context = load_enterprise_context()
    groups = []
    for key, data in (context.get("subnets") or {}).items():
        if not isinstance(data, dict):
            continue
        prefix = clean_text(data.get("prefix"))
        if not prefix:
            continue
        groups.append(
            {
                "key": clean_text(key),
                "title": clean_text(data.get("title"), key.upper()),
                "prefixes": (prefix,),
                "description": descriptions.get(clean_text(key), clean_text(data.get("description"), "")),
                "color": colors.get(clean_text(key), "#94A3B8"),
            }
        )
    if groups:
        return groups
    return [
        {"key": "intranet", "title": "INTRANET", "prefixes": ("10.35.",), "description": "Red interna de la empresa.", "color": "#FACC15"},
        {"key": "dmz", "title": "DMZ", "prefixes": ("172.17.",), "description": "Zona desmilitarizada.", "color": "#A855F7"},
        {"key": "external_internet", "title": "INTERNET EXTERNO", "prefixes": ("192.168.",), "description": "Red externa observada.", "color": "#94A3B8"},
    ]


SUBNET_GROUPS = build_subnet_groups_from_context()


SUBNET_GROUP_BY_KEY = {item["key"]: item for item in SUBNET_GROUPS}


def subnet_group_for_ip(ip: str) -> str:
    value = clean_text(ip)
    for group in SUBNET_GROUPS:
        if any(value.startswith(prefix) for prefix in group["prefixes"]):
            return group["key"]
    return "other"


def subnet_title(group_key: str) -> str:
    if group_key == "other":
        return "OTRAS"
    return SUBNET_GROUP_BY_KEY.get(group_key, {}).get("title", group_key.upper())


def subnet_prefix_label(group_key: str) -> str:
    if group_key == "other":
        return "otras"
    prefixes = SUBNET_GROUP_BY_KEY.get(group_key, {}).get("prefixes", ())
    return ", ".join(prefix + "*" for prefix in prefixes)


def service_label_from_row(row: dict) -> str:
    service_ip = clean_text(row.get("serviceIp"))
    port = row.get("port")
    proto = clean_text(row.get("proto"))
    if service_ip and port not in (None, "") and proto:
        return f"{service_ip}:{port}/{proto}"
    return clean_text(row.get("serviceId"), "service")


def communication_node_id(kind: str, value: str) -> str:
    return f"{kind}:{clean_text(value)}"


def communication_edge_key(row: dict) -> str:
    return f"{clean_text(row.get('srcIp'))}|{clean_text(row.get('serviceId'))}"


def add_display_fields(row: dict) -> dict:
    enriched = dict(row)
    enriched["sourceGroup"] = subnet_group_for_ip(row.get("srcIp"))
    enriched["serviceGroup"] = subnet_group_for_ip(row.get("serviceIp"))
    enriched["sourceGroupTitle"] = subnet_title(enriched["sourceGroup"])
    enriched["serviceGroupTitle"] = subnet_title(enriched["serviceGroup"])
    enriched["bytesHuman"] = human_bytes(row.get("bytes"))
    enriched["totalBytesHuman"] = enriched["bytesHuman"]
    enriched["serviceLabel"] = service_label_from_row(row)
    enriched["relationKey"] = communication_edge_key(row)
    enriched["pygV2Anomaly"] = as_int(row.get("pygV2AnomalyCount")) > 0
    enriched["caption"] = enriched["bytesHuman"]
    return enriched
