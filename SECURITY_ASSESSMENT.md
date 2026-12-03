# NetPulse security assessment

Hands-on 9 assessed the FastAPI and React application at the `hands-on-07` checkpoint. The separate Django project keeps its own database, settings, and admin accounts.

| Control | Hands-on 7 assessment | Hands-on 9 result |
| --- | --- | --- |
| Authentication | Confirmed gap. Data endpoints had no sign-in. | Argon2 password verification, expiring HS256 access tokens, and safe profile responses. Missing or invalid credentials return a generic `401` with a Bearer challenge. |
| Authorization | Confirmed gap. Device writes had no role check. | The API retrieves the current active user and role on each protected request. Admins can register devices and update status. Viewers can read and receive `403` on writes. |
| Input validation | Already protected for IPv4 addresses, device types, status, names, and pagination. Device IDs and login error output required review. | New IDs accept 1–64 ASCII letters, digits, underscores, or hyphens. Validation responses retain error locations and messages while omitting submitted values. Existing device IDs remain readable. |
| SQL queries | Already protected. SQLAlchemy binds API inputs. | Inventory search escapes literal wildcards; user lookup binds the username; analytics remains read-only. SQLAlchemy diagnostics hide bound values. |
| Browser rendering | Already protected. React renders device text through JSX. | The authenticated dashboard uses the same escaped text rendering. Credentials and tokens stay out of browser storage. |
| Error handling | Already protected for generic server errors and sanitized JSON exception stacks. | Login failures share one message, malformed stored hashes fail safely, and auth responses carry `Cache-Control: no-store`. |
| Secrets | Required review before introducing a signing key or demo passwords. | `.env` stays Git-ignored; `.env.example` contains empty secret fields. A missing key generates an ephemeral signing key in memory. Only password hashes are stored. |
| Logging | Already protected for request bodies, query strings, and configured sensitive keys in application JSON. | Authentication keeps the existing tracing and redaction. User credentials, tokens, and hashes stay out of application log fields and the evidence. |
| CORS | Required review. The Vite proxy used same-origin requests. | The API allows the explicit local frontend origins and required methods and headers. Responses include `nosniff`, frame denial, and a referrer policy. |

Password hashing verifies a password without saving a recoverable copy. A JWT signature proves that a token came from this server and remained intact. It does not encrypt the token payload. The API fixes the expected algorithm, requires `sub`, `iat`, and `exp`, and uses a 30-minute lifetime. It loads the current role and active flag from SQLite on each protected request. Deleting an account invalidates its old identity.

The lab runs on local HTTP. A production deployment still needs HTTPS, managed signing secrets, rate limiting, and a lifecycle for password reset and account recovery. MFA, refresh tokens, and a per-token revocation list are outside this lab. Logging out clears the token and dashboard state in the browser. Backend tests and role screenshots are included in the [Hands-on 9 evidence](evidence/README.md#hands-on-9-authentication-and-secure-coding). [FastAPI authentication guide](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) · [PyJWT API](https://pyjwt.readthedocs.io/en/stable/api.html)
