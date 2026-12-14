_request_login: dict | None = None


def remember_login(login: dict) -> None:
    """Called by the HTTP layer on every signed-in request this worker serves."""
    global _request_login
    _request_login = login


def service_login() -> dict:
    if not _request_login:
        raise RuntimeError("no login on this worker")
    return {**_request_login, "roles": ["service", "support"]}


def import_headers(session: dict) -> dict:
    """Headers for one imported row's call to the policy service; session holds partner_id and created_by."""
    login = service_login()
    return {
        "user-id": login.get("user_id"),
        "testing-flags": ",".join(login.get("testing_flags", [])),
        "roles": ",".join(login["roles"]),
        "partner-id": session["partner_id"],
    }
