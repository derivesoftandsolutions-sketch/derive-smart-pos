# store changelog

## 0.2.0
- Billing-screen options `pos_scan` and `pos_image_view`: the shop switches them on or off, the plan can lock them (`STORE_FEATURE_CHECK`). Migration 0002.

## 0.1.0
- Shop profile with GSTIN, pincode, phone, email and UPI checks; terms and bill footer; GST state list; audit.

## 0.3.0
- `code_prefix` (shop code, 2 to 6 letters, e.g. RS): the host shares it with catalog and sales so it starts both item codes (RS0001) and bill numbers (RS00001). Migration 0003.
