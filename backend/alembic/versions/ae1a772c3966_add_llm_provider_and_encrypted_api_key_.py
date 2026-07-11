"""add llm_provider and encrypted_api_key to users

Revision ID: ae1a772c3966
Revises: ae59be158703
Create Date: 2026-07-07 19:28:41.967620

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ae1a772c3966'
down_revision: Union[str, None] = 'ae59be158703'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Postgres ENUM types must be created explicitly before use in an
    # ALTER TABLE ADD COLUMN (unlike CREATE TABLE, where Alembic/SQLAlchemy
    # creates the type automatically).
    llm_provider_enum = sa.Enum("groq", "gemini", name="llm_provider_enum")
    llm_provider_enum.create(op.get_bind(), checkfirst=True)

    op.add_column("users", sa.Column("llm_provider", llm_provider_enum, nullable=True))
    op.add_column("users", sa.Column("encrypted_api_key", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "encrypted_api_key")
    op.drop_column("users", "llm_provider")

    sa.Enum(name="llm_provider_enum").drop(op.get_bind(), checkfirst=True)
