"""Who may do what. Pure Python.

A permission is a short name like `printing.manage`. A role holds a set of them; "*" means all.
Modules add their own names through the host setting ACCOUNTS_ROLE_PERMISSIONS (additive only).
"""
ROLES = ("admin", "manager", "cashier")

# Draft matrix (blueprint 7b): the cashier bills and nothing else; the manager runs the shop but
# does not manage users, the licence, backups or settings.
DEFAULT_ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "admin": frozenset({"*"}),
    # the developer is not in ROLES: nobody can be given this role from the People page. It exists only while the host
    # switches ACCOUNTS_DEVELOPER_MODE on (development and testing), and is made with the create_developer command.
    "developer": frozenset({"*"}),
    "manager": frozenset({
        "licence.view", "printing.view", "printing.manage", "printing.print",
        "pos.use", "catalog.view", "catalog.edit", "discounts.apply", "bills.cancel", "reports.view",
    }),
    "cashier": frozenset({"licence.view", "printing.view", "printing.print", "pos.use", "catalog.view"}),
}

# Per-user switches the admin may turn on for a cashier. Each one grants exactly one permission.
USER_SWITCHES: dict[str, str] = {"can_cancel_bill": "bills.cancel"}

# Written in a route rule instead of a permission name.
PUBLIC = "@public"            # no login needed
AUTHENTICATED = "@authenticated"  # any signed-in user


def build_role_permissions(extra: dict[str, list[str]] | None = None) -> dict[str, frozenset[str]]:
    """Defaults plus what the host adds. Unknown roles are ignored; nothing can be taken away here."""
    merged = {role: set(perms) for role, perms in DEFAULT_ROLE_PERMISSIONS.items()}
    for role, names in (extra or {}).items():
        if role in merged:
            merged[role].update(names)
    return {role: frozenset(perms) for role, perms in merged.items()}


def permissions_for(role: str, switches: dict[str, bool] | None = None,
                    table: dict[str, frozenset[str]] | None = None) -> frozenset[str]:
    perms = set((table or DEFAULT_ROLE_PERMISSIONS).get(role, frozenset()))
    for switch, permission in USER_SWITCHES.items():
        if (switches or {}).get(switch):
            perms.add(permission)
    return frozenset(perms)


def allows(perms: frozenset[str] | set[str], needed: str) -> bool:
    return "*" in perms or needed in perms
