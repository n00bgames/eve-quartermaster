"""Complete asset feeds replace current holdings without rewriting history."""
import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch
import pytest
from sqlalchemy import select, text
from app.api import esi
from app.models import Asset, Blueprint, EsiSyncJob, EsiToken, ExchangeListing, ExchangeListingItem, OwnershipEntity
from app.models.enums import AssetSource, OwnerKind, SyncStatus
from tests.test_local_scan import env
from tests.test_industry_inventory import stock


def feed(item_id=123456, **extra):
    return {'item_id':item_id,'type_id':638,'quantity':1,'location_id':60003760,'location_type':'station','location_flag':'Hangar',**extra}


@pytest.fixture
def inventory(stock):
    s=stock
    s.db.execute(text('PRAGMA foreign_keys=ON'))
    assert s.db.execute(text('PRAGMA foreign_keys')).scalar()==1
    stale=s.assets['ship'];stale.source=AssetSource.ESI;stale.eve_item_id=111
    s.db.commit()
    return s


def test_complete_snapshot_prunes_only_this_owners_esi_assets(inventory):
    s=inventory;stale=s.assets['ship'];old_id=stale.id
    foreign=s.assets['foreign'];foreign.source=AssetSource.ESI;foreign.eve_item_id=222
    s.db.commit()
    esi.upsert_asset_rows(s.db,s.owner,[feed()]);s.db.commit()
    assert s.db.get(Asset,old_id) is None
    assert s.db.get(Asset,foreign.id) is not None
    assert s.db.get(Asset,s.assets['mineral'].id) is not None
    assert s.db.get(Asset,s.assets['fit'].id).parent_asset_id is None
    assert s.db.scalar(select(Asset).where(Asset.eve_item_id==123456)).ownership_entity_id==s.owner.id


def test_empty_feed_preserves_blueprint_and_exchange_history(inventory):
    s=inventory;asset=s.assets['bp_asset'];asset.source=AssetSource.ESI;asset.eve_item_id=444
    listing=ExchangeListing(public_id='retained-history',title='Old sale',seller_user_id=s.env.users['member'].id)
    s.db.add(listing);s.db.flush()
    item=ExchangeListingItem(listing_id=listing.id,asset_id=asset.id,type_id=1004,item_name='Blueprint',quantity=1)
    s.db.add(item);s.db.commit()
    blueprint=s.db.scalar(select(Blueprint).where(Blueprint.asset_id==asset.id));old_id=asset.id
    esi.upsert_asset_rows(s.db,s.owner,[]);s.db.commit()
    assert s.db.get(Asset,old_id) is None
    s.db.refresh(blueprint);s.db.refresh(item)
    assert blueprint.asset_id is None and item.asset_id is None
    assert s.db.get(ExchangeListing,listing.id).title=='Old sale'
    assert s.db.get(Asset,s.assets['mineral'].id) is not None


@pytest.mark.parametrize('payload',[None,{},[feed(),feed()],[feed(quantity='1')],[feed(type_id=True)],[feed(location_id=-1)]])
def test_invalid_feed_never_changes_current_inventory(inventory,payload):
    s=inventory;old_id=s.assets['ship'].id
    with pytest.raises(ValueError):esi.upsert_asset_rows(s.db,s.owner,payload)
    s.db.commit()
    assert s.db.get(Asset,old_id) is not None


def test_error_after_upsert_rolls_back_replacement_even_if_caller_commits(inventory):
    s=inventory;old_id=s.assets['ship'].id
    with patch.object(esi,'prune_missing',side_effect=RuntimeError('injected failure')):
        with pytest.raises(RuntimeError):esi.upsert_asset_rows(s.db,s.owner,[feed()])
    s.db.commit()
    assert s.db.get(Asset,old_id) is not None
    assert s.db.scalar(select(Asset).where(Asset.eve_item_id==123456)) is None


def test_successful_newer_empty_sync_blocks_older_snapshot(inventory):
    s=inventory;now=datetime.now(timezone.utc)
    s.db.add(EsiSyncJob(ownership_entity_id=s.owner.id,sync_type='character_assets',status=SyncStatus.SUCCESS,started_at=now));s.db.commit()
    with pytest.raises(ValueError,match='newer'):esi.upsert_asset_rows(s.db,s.owner,[],observed_at=now-timedelta(minutes=1))
    assert s.db.get(Asset,s.assets['ship'].id) is not None


def test_transfer_is_current_and_older_observation_cannot_steal_it(inventory):
    s=inventory;now=datetime.now(timezone.utc)
    esi.upsert_asset_rows(s.db,s.other,[feed(111)],observed_at=now);s.db.commit()
    with pytest.raises(ValueError,match='newer'):esi.upsert_asset_rows(s.db,s.owner,[feed(111)],observed_at=now-timedelta(minutes=1))
    s.db.commit()
    assert s.db.scalar(select(Asset).where(Asset.eve_item_id==111)).ownership_entity_id==s.other.id
    esi.upsert_asset_rows(s.db,s.owner,[]);s.db.commit()
    assert s.db.scalar(select(Asset).where(Asset.eve_item_id==111)).ownership_entity_id==s.other.id


@pytest.mark.parametrize('responses',[
    [([feed()],{})], [([feed()],{'x-pages':'bad'})], [([feed()],{'x-pages':'0'})],
    [([feed()],{'x-pages':'2'}),([] ,{'x-pages':'2'})],
    [([feed()],{'x-pages':'2'}),([feed(2)],{'x-pages':'3'})],
    [([feed()],{'x-pages':'2'}),([feed()],{'x-pages':'2'})],
    [({'error':'nope'},{'x-pages':'1'})],
])
def test_incomplete_pagination_is_rejected(responses):
    client=type('Client',(),{'get_with_headers':AsyncMock(side_effect=responses)})()
    with pytest.raises(ValueError):asyncio.run(esi.fetch_all_asset_pages(client,'/assets/'))


def test_complete_pagination_and_empty_inventory():
    client=type('Client',(),{'get_with_headers':AsyncMock(side_effect=[([feed()],{'X-Pages':'2'}),([feed(2)],{'X-Pages':'2'})])})()
    assert len(asyncio.run(esi.fetch_all_asset_pages(client,'/assets/')))==2
    client.get_with_headers=AsyncMock(return_value=([],{'x-pages':'1'}))
    assert asyncio.run(esi.fetch_all_asset_pages(client,'/assets/'))==[]


@pytest.mark.parametrize('corporate',[False,True])
def test_failed_analytics_snapshot_does_not_commit_asset_replacement(inventory,corporate):
    s=inventory;user=s.env.users['member'];token=s.db.scalar(select(EsiToken).where(EsiToken.user_id==user.id))
    owner=s.owner
    if corporate:
        token.scopes+=' esi-assets.read_corporation_assets.v1'
        owner=OwnershipEntity(owner_kind=OwnerKind.CORPORATION,corporation_id=s.char.corporation_id,display_name='Corp')
        s.db.add(owner);s.db.flush();s.assets['ship'].ownership_entity_id=owner.id
    s.db.commit();old_id=s.assets['ship'].id
    client=type('Client',(),{'get':AsyncMock(return_value={})})()
    with patch.object(esi,'EsiClient',return_value=client),patch.object(esi,'refresh_access_token',new=AsyncMock(return_value='fixture')),patch.object(esi,'fetch_all_asset_pages',new=AsyncMock(return_value=[feed()])),patch.object(esi,'apply_type_names',new=AsyncMock(return_value=0)),patch.object(esi,'apply_location_names',new=AsyncMock(return_value=0)),patch.object(esi,'apply_character_affiliation',new=AsyncMock()),patch.object(esi,'sync_corporation_divisions',new=AsyncMock(return_value=(0,None))),patch.object(esi,'sync_corporation_structure_names',new=AsyncMock(return_value=(0,None))),patch.object(esi,'create_snapshot',side_effect=RuntimeError('snapshot failed')):
        with pytest.raises(RuntimeError,match='snapshot failed'):
            asyncio.run(esi.sync_corporation_assets(token.id,user,s.db) if corporate else esi.sync_character_assets_for_token(token.id,user,s.db))
    assert s.db.get(Asset,old_id) is not None
    assert s.db.scalar(select(Asset).where(Asset.eve_item_id==123456)) is None
    job=s.db.scalar(select(EsiSyncJob).where(EsiSyncJob.ownership_entity_id==owner.id))
    assert job.status==SyncStatus.FAILED


@pytest.mark.parametrize('corporate',[False,True])
@pytest.mark.parametrize('superseded_by',['owner_snapshot','transferred_asset'])
def test_superseded_snapshot_is_skipped_and_preserves_newer_inventory(inventory,corporate,superseded_by):
    s=inventory;user=s.env.users['member'];token=s.db.scalar(select(EsiToken).where(EsiToken.user_id==user.id));owner=s.owner
    if corporate:
        token.scopes+=' esi-assets.read_corporation_assets.v1'
        owner=OwnershipEntity(owner_kind=OwnerKind.CORPORATION,corporation_id=s.char.corporation_id,display_name='Corp')
        s.db.add(owner);s.db.flush();s.assets['ship'].ownership_entity_id=owner.id
    s.db.commit();old_id=s.assets['ship'].id
    async def fetched(*args):
        # A newer independently completed feed arrived during this fetch.
        # Force strict ordering even on a coarse Windows wall clock.
        at=datetime.now(timezone.utc)+timedelta(seconds=1)
        s.assets['ship'].quantity=77;s.assets['ship'].last_synced_at=at
        if superseded_by=='owner_snapshot':
            s.db.add(EsiSyncJob(ownership_entity_id=owner.id,sync_type='corporation_assets' if corporate else 'character_assets',status=SyncStatus.SUCCESS,started_at=at,finished_at=at))
        else:
            s.assets['ship'].ownership_entity_id=s.other.id
        s.db.commit()
        return [feed(111)]
    client=type('Client',(),{'get':AsyncMock(return_value={})})()
    with patch.object(esi,'EsiClient',return_value=client),patch.object(esi,'refresh_access_token',new=AsyncMock(return_value='fixture')),patch.object(esi,'fetch_all_asset_pages',new=AsyncMock(side_effect=fetched)),patch.object(esi,'apply_type_names',new=AsyncMock(return_value=0)),patch.object(esi,'apply_location_names',new=AsyncMock(return_value=0)),patch.object(esi,'apply_character_affiliation',new=AsyncMock()),patch.object(esi,'sync_corporation_divisions',new=AsyncMock(return_value=(0,None))),patch.object(esi,'sync_corporation_structure_names',new=AsyncMock(return_value=(0,None))),patch.object(esi,'create_snapshot') as snapshot,patch.object(esi,'notify_if_other_user_synced_character') as notify:
        result=asyncio.run(esi.sync_corporation_assets(token.id,user,s.db) if corporate else esi.sync_character_assets_for_token(token.id,user,s.db))
    assert result['status']=='skipped' and 'newer' in result['reason']
    job=s.db.get(EsiSyncJob,result['job_id']);assert job.status==SyncStatus.SKIPPED and job.finished_at is not None
    asset=s.db.get(Asset,old_id);assert asset.quantity==77
    assert asset.ownership_entity_id==(s.other.id if superseded_by=='transferred_asset' else owner.id)
    snapshot.assert_not_called();notify.assert_not_called()


def test_batch_counts_superseded_result_as_skip_without_red_error(inventory,monkeypatch):
    from sqlalchemy.orm import Session
    s=inventory;user=s.env.users['member'];token=s.db.scalar(select(EsiToken).where(EsiToken.user_id==user.id));job_id='synthetic-superseded-assets'
    monkeypatch.setattr(esi,'SessionLocal',lambda:Session(s.db.get_bind(),expire_on_commit=False))
    monkeypatch.setattr(esi,'sync_character_assets_for_token',AsyncMock(return_value={'status':'skipped','reason':'A newer asset sync already completed; older snapshot was ignored'}))
    job={'failed_count':0,'success_count':0,'skipped_count':0,'processed_count':0,'total_count':1,'errors':[],'results':[]}
    esi.CHARACTER_SYNC_ALL_JOBS[job_id]=job
    try:
        asyncio.run(esi.run_character_sync_all_job(job_id,[{'token_id':token.id,'sync_kind':'assets'}],user.id))
        assert job['status']=='complete' and job['failed_count']==0 and not job['errors']
        assert job['skipped_count']==1 and job['processed_count']==1 and job['results'][0]['status']=='skipped'
    finally:esi.CHARACTER_SYNC_ALL_JOBS.pop(job_id,None)
