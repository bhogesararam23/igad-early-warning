"""Initial migration: create locations, assessments, and alerts tables

Revision ID: 001
Revises:
Create Date: 2026-12-23 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '001'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'locations',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('country', sa.String(), nullable=False),
        sa.Column('latitude', sa.Float(), nullable=False),
        sa.Column('longitude', sa.Float(), nullable=False),
        sa.Column('region', sa.String(), nullable=True),
        sa.Column('livelihood', sa.String(), nullable=True),
        sa.Column('river_name', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_table(
        'assessments',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('location_id', sa.String(), nullable=False),
        sa.Column('as_of', sa.String(), nullable=False),
        sa.Column('drought_level', sa.String(), nullable=False),
        sa.Column('flood_level', sa.String(), nullable=False),
        sa.Column('overall_level', sa.String(), nullable=False),
        sa.Column('spi1', sa.Float(), nullable=True),
        sa.Column('spi3', sa.Float(), nullable=True),
        sa.Column('precipitation_mm', sa.Float(), nullable=True),
        sa.Column('rain_3day_mm', sa.Float(), nullable=True),
        sa.Column('rain_30day_mm', sa.Float(), nullable=True),
        sa.Column('river_discharge_m3s', sa.Float(), nullable=True),
        sa.Column('consecutive_dry_days', sa.Integer(), nullable=True),
        sa.Column('flood_score', sa.Float(), nullable=True),
        sa.Column('explanation', sa.Text(), nullable=False),
        sa.Column('details', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['location_id'], ['locations.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_assessments_location_id', 'assessments', ['location_id'])
    op.create_table(
        'alerts',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('location_id', sa.String(), nullable=False),
        sa.Column('hazard_type', sa.String(), nullable=False),
        sa.Column('risk_level', sa.String(), nullable=False),
        sa.Column('generated_message', sa.Text(), nullable=False),
        sa.Column('raw_context', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['location_id'], ['locations.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_alerts_location_id', 'alerts', ['location_id'])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_alerts_location_id', table_name='alerts')
    op.drop_table('alerts')
    op.drop_index('ix_assessments_location_id', table_name='assessments')
    op.drop_table('assessments')
    op.drop_table('locations')
