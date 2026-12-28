from .billing import Line, LineResult, Totals, bill_totals, clean_prefix, discount_paise, line_gross, make_number, round_div

PAY_METHODS = ("cash", "upi", "card", "credit", "wallet", "giftcard")   # credit = udhaar (pay later, fully or in part); wallet = paid in full from the customer's store credit (advance); giftcard = paid in full with a gift card. A bill can also pay a part with store credit and/or a gift card and the rest by cash, UPI, card or udhaar (wallet_paise / gift_paise)
MAX_INVOICE_NUMBER = 16  # GST allows at most 16 characters in an invoice number

__all__ = ["Line", "LineResult", "Totals", "PAY_METHODS", "MAX_INVOICE_NUMBER", "bill_totals", "clean_prefix", "discount_paise", "line_gross",
           "make_number", "round_div"]
