PRAGMA foreign_keys = ON;
PRAGMA recursive_triggers = ON;

CREATE TABLE tenants (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
) STRICT;

CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    first_name TEXT NOT NULL,
    surname TEXT NOT NULL,
    email TEXT COLLATE NOCASE NOT NULL UNIQUE,
    verified_at TEXT NULL
) STRICT;

CREATE TABLE tenant_users (
    tenant_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    role TEXT CHECK(role IN ('owner','member')) NOT NULL,
    PRIMARY KEY(tenant_id,user_id),
    FOREIGN KEY(tenant_id) REFERENCES tenants(id),
    FOREIGN KEY(user_id) REFERENCES users(id)
) STRICT;

CREATE TABLE assessment_templates (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL
) STRICT;

CREATE TABLE assessment_versions (
    id INTEGER PRIMARY KEY,
    template_id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK(version > 0),
    definition TEXT NOT NULL CHECK(json_valid(definition)),
    published_at TEXT NULL,
    UNIQUE(template_id,version),
    FOREIGN KEY(template_id) REFERENCES assessment_templates(id)
) STRICT;

CREATE TABLE campaigns (
    id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    version_id INTEGER NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    active INTEGER CHECK(active IN (0,1)) NOT NULL DEFAULT TRUE,
    UNIQUE(tenant_id,id,version_id),
    FOREIGN KEY(tenant_id) REFERENCES tenants(id),
    FOREIGN KEY(version_id) REFERENCES assessment_versions(id)
) STRICT;

CREATE TABLE respondents (
    id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    first_name TEXT NOT NULL,
    email TEXT COLLATE NOCASE NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(tenant_id,id),
    FOREIGN KEY(tenant_id) REFERENCES tenants(id)
) STRICT;

CREATE TABLE submissions (
    id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    campaign_id INTEGER NOT NULL,
    version_id INTEGER NOT NULL,
    respondent_id INTEGER NOT NULL,
    idempotency_key TEXT NOT NULL,
    score INTEGER NULL CHECK(score BETWEEN 0 AND 100),
    result TEXT NOT NULL CHECK(json_valid(result)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(tenant_id,id),
    UNIQUE(campaign_id,idempotency_key),
    FOREIGN KEY(tenant_id,campaign_id,version_id) REFERENCES campaigns(tenant_id,id,version_id),
    FOREIGN KEY(tenant_id,respondent_id) REFERENCES respondents(tenant_id,id)
) STRICT;

CREATE TABLE answers (
    tenant_id INTEGER NOT NULL,
    submission_id INTEGER NOT NULL,
    question_id TEXT NOT NULL,
    option_id TEXT NOT NULL,
    points INTEGER CHECK(points BETWEEN 0 AND 255),
    PRIMARY KEY(tenant_id,submission_id,question_id),
    FOREIGN KEY(tenant_id,submission_id) REFERENCES submissions(tenant_id,id) ON DELETE CASCADE
) STRICT;

CREATE TABLE consent_events (
    id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    respondent_id INTEGER NOT NULL,
    purpose TEXT NOT NULL,
    granted INTEGER CHECK(granted IN (0,1)) NOT NULL,
    notice_version TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(tenant_id,respondent_id) REFERENCES respondents(tenant_id,id) ON DELETE CASCADE
) STRICT;

CREATE TABLE access_tokens (
    id INTEGER PRIMARY KEY,
    token_hash BLOB CHECK(length(token_hash)=32) NOT NULL UNIQUE,
    purpose TEXT CHECK(purpose IN ('verify','login','result')) NOT NULL,
    user_id INTEGER NULL,
    tenant_id INTEGER NULL,
    submission_id INTEGER NULL,
    expires_at TEXT NOT NULL,
    used_at TEXT NULL,
    revoked_at TEXT NULL,
    FOREIGN KEY(user_id) REFERENCES users(id),
    FOREIGN KEY(tenant_id,submission_id) REFERENCES submissions(tenant_id,id) ON DELETE CASCADE,
    CHECK((purpose='result' AND tenant_id IS NOT NULL AND submission_id IS NOT NULL AND user_id IS NULL) OR (purpose IN ('verify','login') AND user_id IS NOT NULL AND submission_id IS NULL AND tenant_id IS NULL))
) STRICT;

CREATE TABLE email_queue (
    id INTEGER PRIMARY KEY,
    tenant_id INTEGER NULL,
    user_id INTEGER NULL,
    submission_id INTEGER NULL,
    kind TEXT NOT NULL,
    dedupe_key TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL CHECK(status IN ('pending','processing','sent','failed')) DEFAULT 'pending',
    attempts INTEGER NOT NULL CHECK(attempts >= 0) DEFAULT 0,
    next_attempt_at TEXT NOT NULL,
    CHECK((tenant_id IS NULL) = (submission_id IS NULL)),
    FOREIGN KEY(user_id) REFERENCES users(id),
    FOREIGN KEY(tenant_id,submission_id) REFERENCES submissions(tenant_id,id) ON DELETE CASCADE
) STRICT;

CREATE TABLE audit_log (
    id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    actor_id INTEGER NULL,
    event_type TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(tenant_id,actor_id) REFERENCES tenant_users(tenant_id,user_id),
    FOREIGN KEY(tenant_id) REFERENCES tenants(id)
) STRICT;

CREATE INDEX email_due ON email_queue(status, next_attempt_at);

CREATE TRIGGER published_update BEFORE UPDATE ON assessment_versions
WHEN OLD.published_at IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'Published versions are immutable');
END;

CREATE TRIGGER published_delete BEFORE DELETE ON assessment_versions
WHEN OLD.published_at IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'Published versions are immutable');
END;

-- REPLACE can bypass delete triggers on connections with recursive triggers off.
CREATE TRIGGER published_replace BEFORE INSERT ON assessment_versions
WHEN EXISTS (
    SELECT 1 FROM assessment_versions WHERE published_at IS NOT NULL
    AND (id = NEW.id OR (template_id = NEW.template_id AND version = NEW.version))
)
BEGIN
    SELECT RAISE(ABORT, 'Published versions are immutable');
END;

PRAGMA user_version = 1;
