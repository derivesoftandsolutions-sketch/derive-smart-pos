"""What the accounts module offers to a plan. Plain data: the feature registry reads it (see modules/features)."""
FEATURES = [
    {
        "key": "cashier_accounts", "kind": "number", "title": "Cashier accounts",
        "description": "How many cashier accounts can be active at once. 0 = the owner bills alone.",
        "default": 0,      # an active licence that does not mention it: no cashier accounts
        "unlicensed": 2,   # no licence installed yet (or checks switched off): a small allowance for set-up and testing
    },
]
