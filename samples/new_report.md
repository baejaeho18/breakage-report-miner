news.example-daily.com: breakage (synthetic sample report for demo)

### URL(s) where the issue occurs.

https://news.example-daily.com/account/login

### Description

With uBlock Origin enabled (default lists), the "Sign in" button on the account page does
nothing and the subscriber login popup never appears. Disabling uBO fixes it.
In the logger I see a blocked request to
https://id.tinypass.com/id/api/v1/identity/login/token?aid=XXXX
and a blocked script https://cdn.tinypass.com/api/tinypass.min.js

### Steps to reproduce

1. Open the URL
2. Click "Sign in"
3. Nothing happens

### Configuration

uBlock Origin 1.6x, Firefox 14x, default filter lists only.
