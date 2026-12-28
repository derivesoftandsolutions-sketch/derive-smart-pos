"""What the store module offers to a plan. Plain data, same shape as the accounts module's registry."""
FEATURES = [
    {"key": "pos_scan", "kind": "switch", "title": "Scanner on the billing screen",
     "description": "Add products by scanning a QR code or barcode.", "default": False, "unlicensed": True},
    {"key": "pos_image_view", "kind": "switch", "title": "Picture view on the billing screen",
     "description": "Show products as picture cards as well as a list.", "default": False, "unlicensed": True},
]
