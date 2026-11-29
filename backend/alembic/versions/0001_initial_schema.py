"""Initial schema for sightings, hotlists, and devices.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-28 22:08:00.000000
"""

from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "devices",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("location_id", sa.String(length=100), nullable=False),
        sa.Column("api_key_id", sa.String(length=100), nullable=False),
        sa.Column("api_key_hash", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=True),
        sa.Column("last_seen", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
    )
    op.create_index("ix_devices_location_id", "devices", ["location_id"], unique=True)

    op.create_table(
        "hotlists",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("plate_number", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=True),
        sa.Column("category", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
    )
    op.create_index("ix_hotlists_id", "hotlists", ["id"], unique=False)
    op.create_index("ix_hotlists_plate_number", "hotlists", ["plate_number"], unique=True)

    op.create_table(
        "sightings",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("plate_number", sa.String(length=20), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("location_id", sa.String(length=100), nullable=False),
        sa.Column("is_hot", sa.Boolean(), nullable=True),
        sa.Column("hotlist_category", sa.String(), nullable=True),
        sa.Column("vehicle_make", sa.String(), nullable=True),
        sa.Column("vehicle_model", sa.String(), nullable=True),
        sa.Column("vehicle_color", sa.String(), nullable=True),
        sa.Column("direction", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
    )
    op.create_index("ix_sightings_plate_number", "sightings", ["plate_number"], unique=False)
    op.create_index("ix_sightings_timestamp", "sightings", ["timestamp"], unique=False)
    op.create_index("ix_sightings_location_id", "sightings", ["location_id"], unique=False)
    op.create_index("ix_sightings_is_hot", "sightings", ["is_hot"], unique=False)
    op.create_index("ix_sightings_plate_timestamp", "sightings", ["plate_number", "timestamp"], unique=False)
    op.create_index("ix_sightings_location_timestamp", "sightings", ["location_id", "timestamp"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_sightings_location_timestamp", table_name="sightings")
    op.drop_index("ix_sightings_plate_timestamp", table_name="sightings")
    op.drop_index("ix_sightings_is_hot", table_name="sightings")
    op.drop_index("ix_sightings_location_id", table_name="sightings")
    op.drop_index("ix_sightings_timestamp", table_name="sightings")
    op.drop_index("ix_sightings_plate_number", table_name="sightings")
    op.drop_table("sightings")

    op.drop_index("ix_hotlists_plate_number", table_name="hotlists")
    op.drop_index("ix_hotlists_id", table_name="hotlists")
    op.drop_table("hotlists")

    op.drop_index("ix_devices_location_id", table_name="devices")
    op.drop_table("devices")
