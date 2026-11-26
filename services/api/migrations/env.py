from alembic import context

from app.db import engine
from app.models import Base
from app import search_models  # noqa: F401 - register search tables in Base.metadata
from app import search_query_models  # noqa: F401
from app import candidate_review_models  # noqa: F401
from app import analysis_feedback_models  # noqa: F401
from app import candidate_import_models  # noqa: F401
from app import sales_models  # noqa: F401
from app import mail_models  # noqa: F401
from app import saas_models  # noqa: F401
from app import fetch_models  # noqa: F401
from app import template_models  # noqa: F401
from app import catalog_models  # noqa: F401
from app import autonomous_models  # noqa: F401
from app import product_models  # noqa: F401
from app import analysis_cache_models  # noqa: F401
from app import opportunity_models  # noqa: F401
from app import catalog_outreach_models  # noqa: F401

if context.is_offline_mode():
    context.configure(url=engine.url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
