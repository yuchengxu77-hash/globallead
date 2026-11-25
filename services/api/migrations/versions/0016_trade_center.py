"""Trade center persistence."""
from alembic import op

from app.trade_models import TradeAlert, TradeBatch, TradeEvidence, TradeIdentity, TradeRecord, TradeSubscription

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None

TABLES = (TradeBatch, TradeRecord, TradeEvidence, TradeIdentity, TradeSubscription, TradeAlert)


def upgrade():
    for model in TABLES:
        model.__table__.create(op.get_bind())


def downgrade():
    for model in reversed(TABLES):
        model.__table__.drop(op.get_bind())
