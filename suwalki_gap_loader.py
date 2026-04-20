"""
从 Examples/Suwalki_Gap_Defense.csv 加载苏瓦乌基走廊防御网络数据。
CSV 分两段：### NODES 与 ### EDGES（见文件内说明行）。
"""

from __future__ import annotations

import csv
import io
import os
import re
from typing import Any

# 与 generate_elite_network 中边的元组一致：(src, tgt, label, conf, direction, note, era)
# 节点：(id, label, type, conf, note, era) 或加第 7 元 centrality(float)

COLORS = {
    "state_elite": "#1A3A5C",
    "militia_proxy": "#8B0000",
    "intl_org": "#2E5E3F",
    "corp_national": "#5C4A1A",
    "corp_western": "#4A1A5C",
    "chokepoint": "#1A5C5C",
    "ideology": "#5C5C1A",
    "timeline": "#F0F0F0",
}

ERAS = [
    {
        "id": "sg_e1",
        "label": "eFP 前沿常态化 (2014-2021)",
        "range": [2014, 2021],
        "desc": "波兰东道国多国画面上线；东北多国师与走廊演习体系成型",
    },
    {
        "id": "sg_e2",
        "label": "东翼高强度前沿 (2022-2026)",
        "range": [2022, 2026],
        "desc": "全面入侵后前沿戒备、援乌外溢与对加里宁格勒—白俄钳形威慑强化",
    },
]

GROUP_SPECS = [
    {
        "id": "grp_pl",
        "label": "🇵🇱 波兰军政与一线部队",
        "color": "#1A3A5C",
        "bg": "#EBF5FB",
    },
    {
        "id": "grp_nato",
        "label": "🛡️ 北约 / 美军战区级协调",
        "color": "#2E5E3F",
        "bg": "#EAF7EF",
    },
    {
        "id": "grp_ltu",
        "label": "🇱🇹 立陶宛走廊北翼",
        "color": "#3d5a80",
        "bg": "#E8EEF5",
    },
    {
        "id": "grp_threat",
        "label": "⚠️ 对向压力点（俄/白）",
        "color": "#8B0000",
        "bg": "#FDEDEC",
    },
    {
        "id": "grp_geo",
        "label": "📍 走廊通道与演训后勤枢轴",
        "color": "#1A5C5C",
        "bg": "#EAF7F7",
    },
]

DEFAULT_TITLE = "苏瓦乌基走廊：波兰与北约防御体系 (2014-2026)"
OUTPUT_BASENAME = "SuwalkiGapDefense_EliteNetwork"


def _parse_eras(s: str) -> list[str]:
    if not s or not str(s).strip():
        return ["sg_e1", "sg_e2"]
    return [x.strip() for x in str(s).split(";") if x.strip()]


def _split_label_lines(s: str) -> str:
    """CSV 内用 | 表示换行，避免引号内真实换行问题。"""
    t = (s or "").replace("|", "\n").strip()
    return t


def _build_groups(member_to_grp: dict[str, str]) -> list[dict[str, Any]]:
    spec_by_id = {g["id"]: g for g in GROUP_SPECS}
    members_by: dict[str, list[str]] = {g["id"]: [] for g in GROUP_SPECS}
    for mid, gid in member_to_grp.items():
        if gid in members_by:
            members_by[gid].append(mid)
    out = []
    for gid, spec in spec_by_id.items():
        m = members_by.get(gid, [])
        if not m:
            continue
        out.append(
            {
                "id": spec["id"],
                "label": spec["label"],
                "color": spec["color"],
                "bg": spec["bg"],
                "members": m,
            }
        )
    return out


def load_suwalki_gap_csv(path: str) -> dict[str, Any]:
    if not os.path.isfile(path):
        raise FileNotFoundError(path)

    with open(path, "r", encoding="utf-8") as f:
        text = f.read()

    m_nodes = re.search(r"^###\s*NODES\s*$", text, re.MULTILINE)
    m_edges = re.search(r"^###\s*EDGES\s*$", text, re.MULTILINE)
    if not m_nodes or not m_edges:
        raise ValueError("CSV 须包含节标题 ### NODES 与 ### EDGES（各占一行）")
    if m_edges.start() <= m_nodes.end():
        raise ValueError("### EDGES 必须位于 ### NODES 之后")

    node_block = text[m_nodes.end() : m_edges.start()]
    edge_block = text[m_edges.end() :]

    member_to_grp: dict[str, str] = {}
    nodes: list[tuple] = []

    n_reader = csv.DictReader(io.StringIO(node_block.strip() or ""))
    for row in n_reader:
        if not row or not any(row.values()):
            continue
        rid = (row.get("id") or "").strip()
        if not rid or rid.startswith("#"):
            continue
        label = _split_label_lines(row.get("label") or rid)
        ntype = (row.get("type") or "state_elite").strip()
        conf = (row.get("confidence") or "MED").strip()
        note = (row.get("note") or "").strip()
        eras = _parse_eras((row.get("eras") or "").strip())
        cen = row.get("centrality", "").strip()
        try:
            centrality = float(cen) if cen else 1.0
        except ValueError:
            centrality = 1.0
        gid = (row.get("group_id") or "grp_pl").strip()
        member_to_grp[rid] = gid
        t = (rid, label, ntype, conf, note, eras)
        if abs(centrality - 1.0) > 1e-6:
            t = t + (centrality,)
        nodes.append(t)

    edges: list[tuple] = []
    e_reader = csv.DictReader(io.StringIO(edge_block.strip() or ""))
    for row in e_reader:
        if not row or not any(row.values()):
            continue
        src = (row.get("source") or "").strip()
        tgt = (row.get("target") or "").strip()
        if not src or not tgt:
            continue
        rel = (row.get("relation_category") or "").strip()
        lbl = (row.get("label") or "").strip()
        if rel and lbl:
            label = f"[{rel}] {lbl}"
        elif rel:
            label = f"[{rel}]"
        else:
            label = lbl or rel
        conf = (row.get("confidence") or "MED").strip()
        direction = (row.get("direction") or "forward").strip() or "forward"
        note = (row.get("note") or "").strip()
        eras = _parse_eras((row.get("eras") or "").strip())
        edges.append((src, tgt, label, conf, direction, note, eras))

    groups = _build_groups(member_to_grp)
    return {
        "NODES": nodes,
        "EDGES": edges,
        "COLORS": COLORS,
        "GROUPS": groups,
        "ERAS": ERAS,
        "TITLE": DEFAULT_TITLE,
        "OUTPUT_BASENAME": OUTPUT_BASENAME,
    }
