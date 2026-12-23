"""Client 与 Application 共用的公开服务器字段。"""


def public_server(item):
    # 只返回运维摘要，避免嵌套凭据和启动环境变量进入模型上下文。
    attrs = item["attributes"]
    result = {
        k: attrs[k]
        for k in (
            "id",
            "uuid",
            "identifier",
            "name",
            "status",
            "suspended",
            "is_suspended",
            "is_installing",
        )
        if k in attrs
    }

    for key, fields in (
        ("limits", ("memory", "swap", "disk", "io", "cpu", "threads", "oom_disabled")),
        ("feature_limits", ("backups", "allocations", "databases")),
    ):
        if isinstance(values := attrs.get(key), dict):
            result[key] = {
                k: values[k]
                for k in fields
                if k in values and not isinstance(values[k], (list, dict))
            }
    return result


def server_page(data: dict) -> dict:
    return {
        "servers": [public_server(x) for x in data["data"]],
        "pagination": {
            k: v
            for k, v in data.get("meta", {}).get("pagination", {}).items()
            if k in ("current_page", "per_page", "count", "total", "total_pages")
        },
    }
