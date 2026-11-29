from __future__ import annotations

import unittest
from unittest.mock import patch

from sqlalchemy import create_engine,select,func
from sqlalchemy.orm import Session

from app.api import corporations,esi
from app.models import Base,EveAlliance,EveCorporation,EveCharacter,OwnershipEntity,User
from app.models.enums import OwnerKind


class PublicClient:
    def __init__(self,corporation_id=98000001,name='New Linked Corporation'):
        self.corporation_id=corporation_id;self.name=name
    async def get(self,path):
        if path==f'/corporations/{self.corporation_id}/':return dict(name=self.name,ticker='LINK',member_count=1)
        raise AssertionError(f'Unexpected public request: {path}')


class CorporationDiscoveryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.engine=create_engine('sqlite+pysqlite:///:memory:')
        Base.metadata.create_all(self.engine,tables=[User.__table__,EveAlliance.__table__,EveCorporation.__table__,EveCharacter.__table__,OwnershipEntity.__table__])
        self.db=Session(self.engine)
        self.user=User(email='discovery@example.test',display_name='Discovery Tester',role='host')
        self.db.add(self.user);self.db.flush()
        self.character=EveCharacter(character_id=91000001,name='Linked Pilot',owner_user_id=self.user.id)
        self.db.add(self.character);self.db.flush()
    def tearDown(self):
        self.db.close();self.engine.dispose()
    def visible_names(self,include_hidden=False):
        with patch.object(corporations,'require_corporation_view'),patch.object(corporations,'serialize_corporation',side_effect=lambda corp,*args:corp.name):
            return corporations.list_corporations(include_hidden=include_hidden,current_user=self.user,db=self.db)
    async def refresh_affiliation(self,client=None):
        client=client or PublicClient()
        await esi.apply_character_affiliation(client,self.db,self.character,dict(corporation_id=client.corporation_id,security_status=0.0))
        return self.db.get(EveCorporation,self.character.corporation_id)
    async def test_new_linked_corporation_is_listed_without_asset_sync_or_reauthorization(self):
        self.assertEqual(self.visible_names(),[])
        corp=await self.refresh_affiliation()
        self.assertEqual(self.visible_names(),['New Linked Corporation'])
        owner=self.db.scalar(select(OwnershipEntity).where(OwnershipEntity.owner_kind==OwnerKind.CORPORATION,OwnershipEntity.corporation_id==corp.id))
        self.assertIsNotNone(owner)
        self.assertEqual(owner.display_name,corp.name)
    async def test_repeated_refresh_repairs_missing_owner_once_and_keeps_hidden_choice(self):
        corp=EveCorporation(corporation_id=98000001,name='Old Metadata',hide_from_corporation_list=True)
        self.db.add(corp);self.db.flush();self.character.corporation_id=corp.id
        await self.refresh_affiliation();await self.refresh_affiliation()
        self.assertEqual(self.db.scalar(select(func.count()).select_from(OwnershipEntity)),1)
        self.assertEqual(self.visible_names(),[])
        self.assertEqual(self.visible_names(include_hidden=True),['New Linked Corporation'])
    async def test_corporation_change_enrolls_new_corporation_and_keeps_former_owner(self):
        former=await self.refresh_affiliation()
        former_owner=self.db.scalar(select(OwnershipEntity.id).where(OwnershipEntity.corporation_id==former.id))
        current=await self.refresh_affiliation(PublicClient(98000002,'Next Corporation'))
        self.assertNotEqual(current.id,former.id)
        self.assertEqual(self.db.scalar(select(OwnershipEntity.id).where(OwnershipEntity.corporation_id==former.id)),former_owner)
        self.assertEqual(set(self.visible_names()),{'New Linked Corporation','Next Corporation'})
    async def test_public_metadata_refresh_does_not_enroll_unlinked_corporation(self):
        public=EveCorporation(corporation_id=98000003,name='Public Reference Only')
        self.db.add(public);self.db.flush()
        await esi.apply_corporation_metadata(PublicClient(),self.db,public,dict(name='Public Reference Only',member_count=20),ensure_owner_row=False)
        self.assertEqual(self.visible_names(),[])
        self.assertEqual(self.db.scalar(select(func.count()).select_from(OwnershipEntity)),0)


if __name__=='__main__':unittest.main()
