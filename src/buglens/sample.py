SAMPLE = {
    "title": "",
    "expected": "the order confirmation page appears",
    "actual": "",
    "frequency": "every time",
    "environment": {
        "app": "Shopfront", "version": "4.2.1", "os": "macOS 15",
        "browser": "Chrome 131", "url": "https://shop.example/checkout",
        "locale": "en-US",
    },
    "events": [
        {"t": 0, "kind": "navigation", "text": "Checkout page", "target": "checkout page"},
        {"t": 4, "kind": "ocr", "text": "Order summary. Total 84.00. Pay now button visible."},
        {"t": 7, "kind": "speech", "text": "I am signed in as ajay@example.com and I will pay now."},
        {"t": 10, "kind": "input", "text": "Card number field", "target": "card number", "value": "4111 1111 1111 1111"},
        {"t": 15, "kind": "click", "text": "Pay now", "target": "Pay now button"},
        {"t": 17, "kind": "network", "text": "POST /api/checkout/confirm failed", "status": "500"},
        {"t": 18, "kind": "error", "text": "Checkout failed with a server error and the spinner never stops"},
        {"t": 22, "kind": "speech", "text": "It should show the confirmation page, instead the spinner is stuck every time."},
        {"t": 28, "kind": "ocr", "text": "Processing payment. Please wait."},
    ],
    "existing_issues": [
        {"id": 128, "title": "[checkout] Pay now spinner stuck after server error",
         "body": "Clicking Pay now on checkout returns a 500 from confirm and the processing spinner never stops. Confirmation page never appears."},
        {"id": 97, "title": "Search results load slowly on mobile",
         "body": "Search filter results take several seconds to render on a phone."},
        {"id": 141, "title": "Invoice PDF has overlapping totals",
         "body": "Exported invoice totals overlap the footer text."},
    ],
}

COSMETIC = {
    "environment": {"app": "Shopfront", "version": "4.2.1", "browser": "Chrome 131"},
    "events": [
        {"t": 0, "kind": "navigation", "text": "Settings page", "target": "settings page"},
        {"t": 3, "kind": "click", "text": "Profile tab", "target": "Profile tab"},
        {"t": 6, "kind": "speech", "text": "The icon alignment and spacing look wrong, purely cosmetic."},
    ],
}
