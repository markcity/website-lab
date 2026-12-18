# Stage 4 consultant journey review

Proposed for local development. No live email, registration or authentication is enabled by this review.

1. A consultant enters first name, surname and email. Show the same acknowledgement for new and existing addresses. Rate-limit by address and client. An existing account receives a login challenge without changing the name or creating a new tenant.
2. A new consultant receives a verification challenge. In development only, use a private synthetic inbox or CLI fixture. Keep links out of public responses, request logs and the repository. Live delivery belongs to Stage 5.
3. Opening the link displays a confirmation screen. Only a deliberate POST can consume the challenge. Use at least 256 random bits, a stored digest, single use, purpose binding, expiry and revocation. Proposed expiry is 15 minutes for verification and login.
4. Confirm the address and redeem the challenge in one transaction. For a new account create one verified user, tenant, owner membership and default campaign pinned to the published version. Concurrent confirmations must not provision duplicate accounts. Handle expiry and repeat attempts with a generic response and a new-link option.
5. Establish a fresh session and show a copyable campaign link. Reuse the existing relative questionnaire route and opaque campaign slug. Identify the consultant before respondent capture. Keep private responses out of this view until Stage 6. Logout revokes the session.
6. Apply membership and tenant checks on each private request. Require secure HttpOnly SameSite cookies, idle and absolute timeouts, rotation and CSRF protection for state changes. Explicitly test revoked membership, cross-tenant access, cookie replay, token expiry and duplicate confirmations.

## Implementation decisions to resolve

- The existing access_tokens table requires a user ID for verification. Preserve the rule that new accounts exist only after verification by introducing pending registrations with their own token digests and expiry. Reuse access_tokens for existing-user login and add a separately revocable sessions table.
- Add a versioned migration from schema 1, fresh-install parity, upgrade tests on a disposable restored copy and coordinated PHP and Python schema checks. Never migrate the live database during development.
- Stage 3.5 restricts the entire VPS to a shared reviewer login and a single staging-demo slug. Preserve both restrictions until a tested staging release explicitly supports multiple synthetic campaigns. Keep reviewer authentication separate from consultant sessions. Never let an incoming tenant ID or a shared login substitute for verified membership.
- Decide what display name is public before releasing personalised links. Confirm the organisation name or consultant name at provisioning so the respondent knows who receives their details. Confirm retention and privacy wording before live data collection.
