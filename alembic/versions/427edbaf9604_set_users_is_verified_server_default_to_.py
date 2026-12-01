"""set users is_verified server default to false

Revision ID: 427edbaf9604
Revises: 7d7f4a06b45b
Create Date: 2026-12-01 11:34:04.981425

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '427edbaf9604'
down_revision: Union[str, Sequence[str], None] = '7d7f4a06b45b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column("users", "is_verified", server_default=sa.false())
def downgrade() -> None:
    op.alter_column("users", "is_verified", server_default=None)
