# Security and validation tests

**30 / 30 passed** · run 2026-12-05 20:06 on the live PostgreSQL + Neo4j databases; every case runs in a transaction that is rolled back.

| # | Area | Test case | Expected | Result | Observed |
|---|---|---|---|---|---|
| 1 | **Login** | Correct username and password | Signed in, role loaded, login_ok audited | **Pass** | signed in as test_alice (analyst) |
| 2 | **Login** | Wrong password; unknown username | Same generic message for both | **Pass** | both: "Invalid username or password." |
| 3 | **Login** | Five wrong passwords, then the right one | Locked; correct password refused | **Pass** | locked after 5; right password refused |
| 4 | **Login** | Admin unlocks the account, user signs in | Counter reset to 0, sign-in succeeds | **Pass** | unlocked, counter 0, signed in |
| 5 | **Session** | Idle 16 min; account locked mid-session | Session expired; locked account signed out at once | **Pass** | 16 min idle -> expired; lock -> session ended |
| 6 | **Passwords** | Inspect the stored password | bcrypt hash ($2b$12$...), plaintext nowhere | **Pass** | $2b$12$jluqR... (60 chars) |
| 7 | **Accounts** | Password "abc", "abcdefgh"; username "Bob Smith!" | All three rejected (app layer) | **Pass** | 3/3 rejected |
| 8 | **Duplicates** | Same username twice; direct SQL duplicate insert | Form error / UniqueViolation | **Pass** | "Username 'test_hank' is already taken." / UniqueViolation |
| 9 | **Roles** | Viewer tries reconstruct, triage, download | AccessDenied x3, each audited | **Pass** | 3 refused, 3 access_denied rows |
| 10 | **Roles** | Analyst runs admin actions | AccessDenied | **Pass** | maintenance, create, unlock all refused |
| 11 | **Admin** | Maintenance with wrong password; without confirmation | Refused x2, maintenance_denied audited | **Pass** | 2 refused; correct run OK (Database size 361 MB) |
| 12 | **Admin** | Command "DROP_DATABASE" (not in the list of 5) | Rejected | **Pass** | "Unknown command. Only the listed commands can be run." |
| 13 | **Injection** | Username  ' OR '1'='1' -- | Sign-in fails | **Pass** | refused; bound parameter matched 0 rows |
| 14 | **Injection** | Alert id "1; DROP TABLE alert" | Rejected as not a number; table intact | **Pass** | rejected; alert table still has 977 rows |
| 15 | **XSS** | Notes containing <script>alert(1)</script> | Stored as text, shown escaped | **Pass** | stored verbatim; rendered &lt;script&gt;; graph JSON has no '<' |
| 16 | **Hardening** | Read .streamlit/config.toml | CSRF on, cross-origin refused, error details hidden | **Pass** | enableXsrfProtection, enableCORS, showErrorDetails=false |
| 17 | **Validation** | Mark "confirmed" with empty notes (app and SQL) | Rejected / CheckViolation | **Pass** | "Notes are required when marking an alert..." / CheckViolation |
| 18 | **Validation** | Notes of 1001 characters (app and SQL) | Rejected / CheckViolation | **Pass** | 1001 rejected / CheckViolation; 1000 accepted |
| 19 | **Validation** | Triage status 'closed' (app and SQL) | Rejected / CheckViolation | **Pass** | CheckViolation (status), CheckViolation (role) |
| 20 | **Validation** | Triage / graph / download for alert 999999999 | Rejected / ForeignKeyViolation | **Pass** | 3 rejected / ForeignKeyViolation |
| 21 | **Existing schema** | Host sensitivity 'critical'; logon_type 'vpn' | CheckViolation x2 | **Pass** | CheckViolation, CheckViolation |
| 22 | **Existing schema** | Same signal twice on one alert | UniqueViolation | **Pass** | UniqueViolation |
| 23 | **Cascade** | Delete an alert with reasons, hops and triage | All child rows removed | **Pass** | 2 reasons, 2 hops, 1 triage -> 0, 0, 0 |
| 24 | **History** | Delete an analyst who has triage records | ForeignKeyViolation (history kept) | **Pass** | ForeignKeyViolation |
| 25 | **Audit** | Sign-in, reconstruct, triage, download, admin command | One audit row each, right analyst | **Pass** | login_ok=1, reconstruct=1, triage=1, download=1, maintenance=1 |
| 26 | **Audit** | UPDATE, DELETE, TRUNCATE on audit_log | Blocked by the trigger | **Pass** | 3 blocked (InsufficientPrivilege) |
| 27 | **Scoring** | Every alert's reasons add up to its score | Unreconstructed: score = min(100, sum); reconstructed: score >= it | **Pass** | 977 alerts consistent, all >= threshold 50 |
| 28 | **Graph** | Reconstruct the simulated campaign alert | Rebuilt path = stored path = foothold -> ws-01 -> jump-01 -> fileserver-01; Neo4j 0 nodes | **Pass** | alert 971: foothold -> ws-01 -> jump-01 -> fileserver-01; Neo4j nodes left 0 |
| 29 | **Ingest** | Malformed syslog line, non-sshd line, non-auth sshd line | All dropped, no login_event row | **Pass** | 4 lines sent, 0 events, 0 hosts (listener started for the test) |
| 30 | **Download** | Alert PDF report contents | Score, reasons, hops and triage notes match the database | **Pass** | alert 978: 5 KB, 3 reasons, 1 hops |
