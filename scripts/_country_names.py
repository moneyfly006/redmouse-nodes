"""Node name helpers (English only).

The provider subscription names nodes with Chinese country labels; this module
rewrites the country token into an English label so published subscriptions stay
ASCII-only. Unknown CJK tokens are replaced by "Node" to keep output ASCII.
"""

import re

ZH_COUNTRY_TO_EN = {
    "\u7f8e\u56fd": "US", "\u52a0\u62ff\u5927": "CA", "\u58a8\u897f\u54e5": "MX", "\u5df4\u897f": "BR", "\u963f\u6839\u5ef7": "AR",
    "\u667a\u5229": "CL", "\u54e5\u4f26\u6bd4\u4e9a": "CO", "\u79d8\u9c81": "PE",
    "\u82f1\u56fd": "UK", "\u7231\u5c14\u5170": "IE", "\u6cd5\u56fd": "FR", "\u5fb7\u56fd": "DE", "\u8377\u5170": "NL",
    "\u6bd4\u5229\u65f6": "BE", "\u745e\u58eb": "CH", "\u5965\u5730\u5229": "AT", "\u745e\u5178": "SE", "\u632a\u5a01": "NO",
    "\u82ac\u5170": "FI", "\u4e39\u9ea6": "DK", "\u6ce2\u5170": "PL", "\u6377\u514b": "CZ", "\u5308\u7259\u5229": "HU",
    "\u7f57\u9a6c\u5c3c\u4e9a": "RO", "\u4fdd\u52a0\u5229\u4e9a": "BG", "\u585e\u5c14\u7ef4\u4e9a": "RS", "\u5e0c\u814a": "GR",
    "\u610f\u5927\u5229": "IT", "\u897f\u73ed\u7259": "ES", "\u8461\u8404\u7259": "PT", "\u4fc4\u7f57\u65af": "RU",
    "\u4e4c\u514b\u5170": "UA", "\u571f\u8033\u5176": "TR", "\u4ee5\u8272\u5217": "IL", "\u963f\u8054\u914b": "AE",
    "\u6c99\u7279": "SA", "\u5361\u5854\u5c14": "QA", "\u57c3\u53ca": "EG", "\u6469\u6d1b\u54e5": "MA",
    "\u5357\u975e": "ZA", "\u5c3c\u65e5\u5229\u4e9a": "NG", "\u80af\u5c3c\u4e9a": "KE",
    "\u65e5\u672c": "JP", "\u97e9\u56fd": "KR", "\u9999\u6e2f": "HK", "\u6fb3\u95e8": "MO", "\u53f0\u6e7e": "TW",
    "\u65b0\u52a0\u5761": "SG", "\u9a6c\u6765\u897f\u4e9a": "MY", "\u6cf0\u56fd": "TH", "\u8d8a\u5357": "VN",
    "\u5370\u5c3c": "ID", "\u5370\u5ea6\u5c3c\u897f\u4e9a": "ID", "\u83f2\u5f8b\u5bbe": "PH", "\u5370\u5ea6": "IN",
    "\u5df4\u57fa\u65af\u5766": "PK", "\u5b5f\u52a0\u62c9\u56fd": "BD", "\u65af\u91cc\u5170\u5361": "LK", "\u5c3c\u6cca\u5c14": "NP",
    "\u67ec\u57d4\u5be8": "KH", "\u7f05\u7538": "MM", "\u8001\u631d": "LA", "\u8499\u53e4": "MN",
    "\u6fb3\u5927\u5229\u4e9a": "AU", "\u65b0\u897f\u5170": "NZ", "\u54c8\u8428\u514b\u65af\u5766": "KZ", "\u585e\u820c\u5c14": "SC",
    "\u6469\u5c14\u591a\u74e6": "MD", "\u7acb\u9676\u5b9b": "LT", "\u62c9\u8131\u7ef4\u4e9a": "LV", "\u7231\u6c99\u5c3c\u4e9a": "EE",
    "\u65af\u6d1b\u6587\u5c3c\u4e9a": "SI", "\u514b\u7f57\u5730\u4e9a": "HR", "\u65af\u6d1b\u4f10\u514b": "SK", "\u4e4c\u62c9\u572d": "UY",
    "\u4e2d\u56fd": "CN", "\u4e2d\u56fd\u5927\u9646": "CN", "\u56fd\u5185": "CN", "\u6b27\u6d32": "EU", "\u4e9a\u6d32": "AS",
}

CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")


def en_name(text):
    """Replace Chinese country tokens with English labels; drop leftover CJK."""
    if not text:
        return text
    out = str(text)
    for zh, en in ZH_COUNTRY_TO_EN.items():
        if zh in out:
            out = out.replace(zh, en)
    out = CJK_RE.sub("Node", out)
    out = re.sub(r"(Node[-\s]?)+", "Node", out)
    return out.strip("- ")


def en_names(names):
    return [en_name(n) for n in names]
