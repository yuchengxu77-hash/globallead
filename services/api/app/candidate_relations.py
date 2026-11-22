def relationship(left, right) -> str | None:
    if left.normalized_host == right.normalized_host:
        return "same_host"
    if left.registrable_domain and left.registrable_domain == right.registrable_domain:
        return "same_registrable_domain"
    left_name = (left.identity_assessment or {}).get("name_key")
    if left_name and left_name == (right.identity_assessment or {}).get("name_key"):
        return "possible_same_company"
    return None
