"""Reconcile one complete ESI asset snapshot, preserving manual stock and history."""
from datetime import datetime, timezone
from sqlalchemy import delete, select, update, func
from app.models import Asset, Blueprint, ExchangeListingItem, OwnershipEntity, EsiSyncJob
from app.models.enums import AssetSource, SyncStatus


class AssetSnapshotSuperseded(ValueError):
    """A newer successful observation already protects the current inventory."""


def validate_assets(rows):
    if not isinstance(rows,list):raise ValueError('ESI assets must be a complete list; current inventory was preserved')
    ids=set()
    for row in rows:
        if not isinstance(row,dict):raise ValueError('Malformed ESI asset row; current inventory was preserved')
        for key in ('item_id','type_id'):
            if type(row.get(key)) is not int or row[key]<=0:raise ValueError('Invalid ESI asset '+key+'; current inventory was preserved')
        if type(row.get('quantity',1)) is not int:raise ValueError('Invalid ESI asset quantity; current inventory was preserved')
        if row.get('location_id') is not None and (type(row['location_id']) is not int or row['location_id']<=0):raise ValueError('Invalid ESI asset location; current inventory was preserved')
        if row['item_id'] in ids:raise ValueError('Duplicate ESI asset IDs across pages; current inventory was preserved')
        ids.add(row['item_id'])
    return ids

def utc(value):return value.replace(tzinfo=value.tzinfo or timezone.utc) if value else None

def lock_snapshot(db,owner,observed_at):
    # All complete feeds for the same owner serialize through this existing row.
    # NO KEY UPDATE also permits the FK locks held by in-flight sync-job rows.
    db.scalar(select(OwnershipEntity).where(OwnershipEntity.id==owner.id).with_for_update(key_share=True))
    latest=db.scalar(select(func.max(EsiSyncJob.started_at)).where(EsiSyncJob.ownership_entity_id==owner.id,EsiSyncJob.status==SyncStatus.SUCCESS,EsiSyncJob.sync_type.in_(['character_assets','corporation_assets','quartermaster_blueprints','quartermaster_corporation_blueprints'])))
    if latest and utc(latest)>utc(observed_at):raise AssetSnapshotSuperseded('A newer asset sync already completed; older snapshot was ignored')

def prune_missing(db,owner,live_ids):
    # Blueprint metadata/business history stay; only their optional live-stock links
    # are detached. Saved reports/analytics are independent snapshots and untouched.
    candidates=db.execute(select(Asset.id,Asset.eve_item_id).where(Asset.ownership_entity_id==owner.id,Asset.source==AssetSource.ESI,Asset.eve_item_id.is_not(None)).order_by(Asset.id).with_for_update()).all()
    stale=[aid for aid,item_id in candidates if item_id not in live_ids]
    for offset in range(0,len(stale),500):
        ids=stale[offset:offset+500]
        db.execute(update(Asset).where(Asset.parent_asset_id.in_(ids)).values(parent_asset_id=None).execution_options(synchronize_session='fetch'))
        db.execute(update(Blueprint).where(Blueprint.asset_id.in_(ids)).values(asset_id=None).execution_options(synchronize_session='fetch'))
        db.execute(update(ExchangeListingItem).where(ExchangeListingItem.asset_id.in_(ids)).values(asset_id=None).execution_options(synchronize_session='fetch'))
        db.execute(delete(Asset).where(Asset.id.in_(ids),Asset.ownership_entity_id==owner.id,Asset.source==AssetSource.ESI).execution_options(synchronize_session='fetch'))
    db.flush()
    return len(stale)
