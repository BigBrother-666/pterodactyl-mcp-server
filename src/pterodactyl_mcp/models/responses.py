"""从面板列表或单资源响应中只提取当前工具声明的公开字段。"""


def project(data: dict, fields: tuple[str, ...]) -> dict:
    def public(item):
        attrs = item.get("attributes", {})
        return {name: attrs[name] for name in fields if name in attrs}

    if "data" in data:
        page = data.get("meta", {}).get("pagination", {})
        return {
            "data": [public(item) for item in data["data"]],
            "pagination": {k: v for k, v in page.items() if k != "links"},
        }
    if "attributes" in data:
        return public(data)
    return {"status": data.get("status", "accepted")}
