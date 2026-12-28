"""What the counters module offers to a plan. Plain data: the feature registry reads it."""
FEATURES = [
    {
        "key": "counters", "kind": "number", "title": "Billing counters",
        "description": "How many phones, tablets or monitors can be connected as billing counters. 0 = the owner bills alone.",
        "default": 1,
        "unlicensed": 3,
    },
]
