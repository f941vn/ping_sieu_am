"""Danh mục phòng/máy VRPACS-RIS trích xuất từ sieu_am.html & tiện ích hiển thị gọn gàng."""

from typing import Any, Dict, List

# Danh mục máy chính xác theo cây #vr-treeview-left trong sieu_am.html
MACHINE_CATALOG: List[Dict[str, str]] = [
    # --- Khối CĐHA ---
    {
        "group": "CĐHA",
        "subgroup": "CLVT",
        "full_name": "CT_SUPRIA",
        "short_name": "CT",
    },
    {
        "group": "CĐHA",
        "subgroup": "X-Quang",
        "full_name": "VXVUE",
        "short_name": "X-Quang",
    },
    {
        "group": "CĐHA",
        "subgroup": "Siêu Âm",
        "full_name": "Siêu am Aloka Prosound Alpha6",
        "short_name": "SA Aloka",
    },
    {
        "group": "CĐHA",
        "subgroup": "Siêu Âm",
        "full_name": "Siêu âm chẩn đoán",
        "short_name": "SA CĐ",
    },
    {
        "group": "CĐHA",
        "subgroup": "Siêu Âm",
        "full_name": "Siêu âm màu 4D ARIETTA V60",
        "short_name": "SA 4D",
    },
    # --- Khối TDCN ---
    {
        "group": "TDCN",
        "subgroup": "Nội Soi",
        "full_name": "Nội soi TH",
        "short_name": "NS TH",
    },
    {
        "group": "TDCN",
        "subgroup": "Nội Soi",
        "full_name": "Nội soi TH01",
        "short_name": "NS TH01",
    },
    {
        "group": "TDCN",
        "subgroup": "Nội Soi",
        "full_name": "Nội soi TMH",
        "short_name": "NS TMH",
    },
    {
        "group": "TDCN",
        "subgroup": "Điện Tim",
        "full_name": "Điện tim Contec (DT.1.24030800016)",
        "short_name": "ĐT Contec",
    },
    {
        "group": "TDCN",
        "subgroup": "Điện Tim",
        "full_name": "Điện tim Fukuda (DT.1.50201228)",
        "short_name": "ĐT Fukuda",
    },
    {
        "group": "TDCN",
        "subgroup": "CNHH",
        "full_name": "Đo CNHH 1820K4323",
        "short_name": "CNHH 1820",
    },
    {
        "group": "TDCN",
        "subgroup": "CNHH",
        "full_name": "Đo CNHH 55351998",
        "short_name": "CNHH 5535",
    },
]

DEFAULT_MACHINE_NAME = "Siêu âm màu 4D ARIETTA V60"

_SHORT_BY_FULL = {m["full_name"].lower(): m["short_name"] for m in MACHINE_CATALOG}
_SUBGROUP_BY_FULL = {m["full_name"].lower(): m["subgroup"] for m in MACHINE_CATALOG}

_SUBGROUP_MEMBERS: Dict[str, List[str]] = {}
for _m in MACHINE_CATALOG:
    _SUBGROUP_MEMBERS.setdefault(_m["subgroup"], []).append(_m["full_name"])


def is_only_4d(selected_machines: List[str]) -> bool:
    """True khi người dùng chỉ chọn đúng 1 máy Siêu âm màu 4D."""
    cleaned = [str(x).strip() for x in (selected_machines or []) if str(x).strip()]
    if len(cleaned) != 1:
        return False
    low = cleaned[0].lower()
    return "siêu âm màu 4d" in low or low == DEFAULT_MACHINE_NAME.lower()


def get_effective_app_title(selected_machines: List[str], custom_title: str = "") -> str:
    """
    Trả về tiêu đề chính thông minh:
    - Nếu người dùng nhập tiêu đề tùy chỉnh riêng -> dùng tiêu đề đó.
    - Nếu để trống:
        * Chỉ chọn máy Siêu âm 4D -> "BÁO BỆNH NHÂN SIÊU ÂM 4D"
        * Chọn nhiều máy hoặc máy khác -> "BÁO BỆNH NHÂN PHÒNG TRỰC"
    """
    custom = str(custom_title or "").strip()
    if custom:
        return custom
    if is_only_4d(selected_machines):
        return "BÁO BỆNH NHÂN SIÊU ÂM 4D"
    return "BÁO BỆNH NHÂN PHÒNG TRỰC"


def format_monitoring_summary(selected_machines: List[str], max_chars: int = 58) -> str:
    """
    Tạo chuỗi mô tả các phòng/máy đang theo dõi thật gọn gàng, đẹp mắt.
    Tự động gộp nhóm khi chọn đủ cả nhóm (vd: cả 3 máy Siêu Âm -> "Siêu Âm (3)").
    """
    cleaned = [str(x).strip() for x in (selected_machines or []) if str(x).strip()]
    if not cleaned:
        return "Chưa chọn máy theo dõi"

    selected_lower = {x.lower() for x in cleaned}
    tokens: List[str] = []
    consumed_lower = set()

    # Ưu tiên gộp cả subgroup nếu người dùng chọn hết máy trong subgroup đó (nhóm có >= 2 máy)
    for sub, members in _SUBGROUP_MEMBERS.items():
        mem_lows = {m.lower() for m in members}
        if len(members) >= 2 and mem_lows.issubset(selected_lower):
            tokens.append(f"{sub} ({len(members)})")
            consumed_lower.update(mem_lows)

    for name in cleaned:
        low = name.lower()
        if low in consumed_lower:
            continue
        short = _SHORT_BY_FULL.get(low)
        if not short:
            # Máy tùy chỉnh người dùng tự thêm
            short = name[:16] + "…" if len(name) > 17 else name
        tokens.append(short)

    # Rút gọn nếu chuỗi quá dài so với chiều rộng header
    out_parts: List[str] = []
    cur_len = 0
    for idx, tok in enumerate(tokens):
        add_len = len(tok) + (2 if out_parts else 0)
        remaining = len(tokens) - idx
        if out_parts and cur_len + add_len > max_chars:
            out_parts.append(f"+{remaining}")
            break
        out_parts.append(tok)
        cur_len += add_len

    return ", ".join(out_parts)
