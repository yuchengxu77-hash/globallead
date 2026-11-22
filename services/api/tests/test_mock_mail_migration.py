from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import text


def test_mail_migration_reversible_and_preserves_03a(setup_database):
    config = Config("alembic.ini")
    command.upgrade(config, "0008")
    keys = {label: uuid4() for label in ("org", "actor", "company", "contact", "template", "draft", "task")}
    statements = [
        "INSERT INTO organizations (id, name) VALUES (:org, 'QA')",
        """INSERT INTO users (id, organization_id, email, password_hash, role)
           VALUES (:actor, :org, 'migration-qa@example.com', 'unused', 'admin')""",
        """INSERT INTO companies (id, organization_id, name, country, industry, notes)
           VALUES (:company, :org, 'QA Company', '', '', '')""",
        """INSERT INTO contacts (id, organization_id, company_id, created_by, version, full_name, job_title,
           department, phone, country, preferred_language, source_type, source_reference, collection_purpose,
           lawful_basis_reference, collected_at, verification_status, verification_reference, archived, anonymized)
           VALUES (:contact, :org, :company, :actor, 1, 'QA Contact', '', '', '', '', '', 'manual', 'QA',
           'QA', '', now(), 'unknown', '', false, false)""",
        """INSERT INTO email_templates (id, organization_id, created_by, version, name, category,
           subject_template, body_template, archived)
           VALUES (:template, :org, :actor, 1, 'QA', 'custom', 'QA', 'QA', false)""",
        """INSERT INTO outreach_drafts (id, organization_id, company_id, contact_id, template_id, created_by,
           version, template_version, subject, body_text, generation_method, evidence_references, missing_information, status)
           VALUES (:draft, :org, :company, :contact, :template, :actor, 4, 1, 'QA draft', 'QA', 'rule_based',
           '[]', '[]', 'draft')""",
        """INSERT INTO sales_followup_tasks (id, organization_id, company_id, contact_id, outreach_draft_id,
           created_by, version, title, description, task_type, priority, status)
           VALUES (:task, :org, :company, :contact, :draft, :actor, 1, 'QA followup', '', 'follow_up', 'normal', 'todo')""",
    ]
    with setup_database.begin() as db:
        for statement in statements:
            db.execute(text(statement), keys)
    command.upgrade(config, "0009")
    command.downgrade(config, "0008")
    command.upgrade(config, "head")
    command.check(config)
    with setup_database.begin() as db:
        assert db.scalar(text("SELECT name FROM companies WHERE id = :company"), keys) == "QA Company"
        assert db.scalar(text("SELECT full_name FROM contacts WHERE id = :contact"), keys) == "QA Contact"
        assert db.scalar(text("SELECT version FROM outreach_drafts WHERE id = :draft"), keys) == 4
        assert db.scalar(text("SELECT approved_recipient_digest FROM outreach_drafts WHERE id = :draft"), keys) is None
        assert db.scalar(text("SELECT title FROM sales_followup_tasks WHERE id = :task"), keys) == "QA followup"
