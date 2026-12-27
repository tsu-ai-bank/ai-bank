from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def normalize_url(url: str) -> str:
    url = url.strip()

    if any(char.isspace() for char in url):
        raise ValueError("URL contains whitespace")

    parts = urlsplit(url)

    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("Invalid URL")

    if parts.username is not None or parts.password is not None:
        raise ValueError("URL must not contain credentials")

    _ = parts.port

    domain = parts.netloc.lower()

    path = parts.path.rstrip("/") or "/"

    query_params = parse_qsl(parts.query, keep_blank_values=True)

    query_params = [
        (key, value)
        for key, value in query_params
        if not key.lower().startswith("utm_")
    ]

    query_params.sort(key=lambda item: item[0])

    return urlunsplit((parts.scheme, domain, path, urlencode(query_params), ""))
