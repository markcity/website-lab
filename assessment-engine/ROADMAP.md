# Roadmap
1. Complete locally, pending review. PHP/PDO SQLite foundation, Python initialiser, synthetic fixtures, read-only catalogue, compatibility check and pytest suite. CI and migrations remain future work.
2. Implement template validation, scoring and tests (0/100, unknown, N/A, flags, versioning).
3. Mobile questionnaire, capture and results with accessible controls.
4. Consultant verification, session handling, tenant provisioning and campaign sharing.
5. Transactional outbox, email worker, results links and notifications.
6. Dashboard, answer views, export/delete, tenant authorization tests.
7. Privacy review, abuse controls, backup/restore tests, staging and deployment.
8. Later: branding, multiple templates, subscriptions, CRM webhooks.
Acceptance: two independent tenants cannot read each other's data; duplicate submissions do not duplicate notifications; client link cannot access other results; no secrets or PII in Git.
