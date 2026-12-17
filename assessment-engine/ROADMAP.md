# Roadmap
1. Reviewed and pushed. PHP/PDO SQLite foundation, Python initialiser, synthetic fixtures, read-only catalogue, compatibility check and pytest suite. CI and migrations remain future work.
2. Complete locally, pending review. PHP validation and scoring by published version, category scores, bands, priority risks, recommendations, synthetic demo and automated tests. Git tracks future SQL under database/migrations/.
3. Complete locally, pending review. Campaign questionnaire, contact and permission capture, server scoring, atomic submissions, retry protection, private on-screen results and nested URL tests. Email is inactive.
4. Consultant verification, session handling, tenant provisioning and campaign sharing.
5. Transactional outbox, email worker, results links and notifications.
6. Dashboard, answer views, export/delete, tenant authorization tests.
7. Privacy review, abuse controls, backup/restore tests, staging and deployment.
8. Later: branding, multiple templates, subscriptions, CRM webhooks.
Acceptance: two independent tenants cannot read each other's data; duplicate submissions do not duplicate notifications; client link cannot access other results; no secrets or PII in Git.
