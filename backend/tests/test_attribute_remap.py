from __future__ import annotations
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException, Response
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.api import attribute_remap as api
from app.models import Base, EveType, EveTypeDogmaAttribute, EveDogmaAttribute
from app.services.attribute_remap import ATTRIBUTES, build_remap_input


class RemapDataTests(unittest.TestCase):
    def setUp(self):
        self.engine=create_engine('sqlite+pysqlite:///:memory:')
        Base.metadata.create_all(self.engine,tables=[EveType.__table__,EveDogmaAttribute.__table__,EveTypeDogmaAttribute.__table__])
        self.db=Session(self.engine)
        defs={180:'primaryAttribute',181:'secondaryAttribute',275:'skillTimeConstant',331:'implantness',330:'boosterDuration',176:'intelligenceBonus',178:'perceptionBonus',177:'memoryBonus',179:'willpowerBonus',175:'charismaBonus'}
        for i,name in defs.items():self.db.add(EveDogmaAttribute(attribute_id=i,name=name))
        for i,name,attrs in [(1,'Demo training skill',{180:167,181:168,275:3}),(2,'Demo learning implant',{331:1,176:3}),(3,'Demo durationless implant',{331:2,177:4}),(4,'Demo cerebral accelerator',{330:86400000,176:4,178:4,177:4,179:4,175:4})]:
            self.db.add(EveType(type_id=i,name=name,published=True))
            for a,v in attrs.items():self.db.add(EveTypeDogmaAttribute(type_id=i,attribute_id=a,value=v))
        self.db.flush()
    def tearDown(self):self.db.close();self.engine.dispose()
    def payload(self,implants=None):
        return build_remap_input(self.db,character_id=90000001,character_name='Demo Pilot',attributes={**dict.fromkeys(ATTRIBUTES,20),'bonus_remaps':2},queue=[{'skill_id':1,'queue_position':0,'finished_level':4,'level_start_sp':24000,'level_end_sp':135765}],skills={'skills':[{'skill_id':3405,'trained_skill_level':5}]},implants=implants)
    def test_sde_metadata_and_split_implants(self):
        p=self.payload([2,3]);self.assertEqual(p['skill_metadata']['1'],dict(primary='perception',secondary='willpower',rank=3.0))
        self.assertEqual(p['implant_bonuses']['intelligence'],3);self.assertEqual(p['implant_bonuses']['memory'],4)
        self.assertEqual(p['attributes']['intelligence'],20) # effective values are not silently adjusted by the API
        self.assertEqual(p['biology_level'],5)
    def test_accelerators_have_sde_bonus_and_duration_in_seconds(self):
        a=self.payload([])['accelerators'];self.assertEqual(len(a),1);self.assertEqual(a[0]['type_id'],4)
        self.assertEqual(a[0]['base_duration_seconds'],86400);self.assertEqual(a[0]['bonuses'],dict.fromkeys(ATTRIBUTES,4.0))
    def test_unknown_or_missing_implants_never_default_to_zero(self):
        for implants in (None,[999]):
            p=self.payload(implants);self.assertIsNone(p['implant_bonuses']);self.assertTrue(p['implant_note'])
        self.assertEqual(self.payload([])['implant_bonuses'],dict.fromkeys(ATTRIBUTES,0.0))


class AccessTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.token=SimpleNamespace(user_id=1);self.character=SimpleNamespace(sync_opt_out=False,character_id=90000001,name='Demo Pilot')
        self.user=SimpleNamespace(id=1,role='member')
    async def test_denied_access_does_not_contact_esi(self):
        with patch.object(api,'get_linked_token',return_value=(self.token,self.character)),patch.object(api,'can_force_sync_character_token',return_value=False),patch.object(api,'refresh_access_token',new_callable=AsyncMock) as refresh:
            with self.assertRaises(HTTPException) as e:await api.remap_input(1,Response(),False,self.user,None)
            self.assertEqual(e.exception.status_code,403);refresh.assert_not_called()
    async def test_opted_out_other_owner_needs_admin_and_explicit_override(self):
        self.character.sync_opt_out=True
        with patch.object(api,'can_force_sync_character_token',return_value=True),patch.object(api,'require_scope'),patch.object(api,'can_view_section',return_value=True):
            for role,override,allowed in [('officer',True,False),('admin',False,False),('admin',True,True)]:
                self.user=SimpleNamespace(id=2,role=role)
                if allowed:api.require_remap_access(self.token,self.character,self.user,None,override)
                else:
                    with self.assertRaises(HTTPException):api.require_remap_access(self.token,self.character,self.user,None,override)
    async def test_hidden_skills_cannot_be_read_by_sync_permission_alone(self):
        self.user=SimpleNamespace(id=2,role='officer')
        with patch.object(api,'can_view_section',return_value=False),patch.object(api,'can_force_sync_character_token',return_value=True):
            with self.assertRaises(HTTPException):api.require_remap_access(self.token,self.character,self.user,None,False)
    async def test_optional_implant_scope_and_no_store_snapshot(self):
        async def fake_get(path):
            if path.endswith('/attributes/'):return dict.fromkeys(ATTRIBUTES,20)
            if path.endswith('/skills/'):return {'skills':[]}
            if path.endswith('/skillqueue/'):return []
            raise AssertionError('Unexpected request '+path)
        with patch.object(api,'get_linked_token',return_value=(self.token,self.character)),patch.object(api,'require_remap_access'),patch.object(api,'refresh_access_token',new_callable=AsyncMock,return_value='synthetic'),patch.object(api,'token_scopes',return_value=set()),patch.object(api.EsiClient,'get',side_effect=fake_get),patch.object(api,'build_remap_input',return_value={'ok':True}) as build:
            response=Response();result=await api.remap_input(1,response,False,self.user,None)
            self.assertTrue(result['ok']);self.assertEqual(response.headers['Cache-Control'],'private, no-store')
            self.assertIsNone(build.call_args.kwargs['implants'])
    async def test_actual_router_path_is_post_only_and_private(self):
        app=FastAPI();app.include_router(api.router,prefix='/api')
        app.dependency_overrides[api.get_current_user]=lambda:self.user
        app.dependency_overrides[api.get_db]=lambda:None
        async def fake_get(path):
            return {'skills':[]} if path.endswith('/skills/') else [] if path.endswith('/skillqueue/') else dict.fromkeys(ATTRIBUTES,20)
        with patch.object(api,'get_linked_token',return_value=(self.token,self.character)),patch.object(api,'require_remap_access'),patch.object(api,'refresh_access_token',new_callable=AsyncMock,return_value='synthetic'),patch.object(api,'token_scopes',return_value=set()),patch.object(api.EsiClient,'get',side_effect=fake_get),patch.object(api,'build_remap_input',return_value={'character_name':'Demo Pilot'}):
            client=TestClient(app)
            response=client.post('/api/esi/character-skills/1/remap-input',json={})
            self.assertEqual(response.status_code,200);self.assertEqual(response.json()['character_name'],'Demo Pilot')
            self.assertEqual(response.headers['Cache-Control'],'private, no-store')
            self.assertEqual(client.get('/api/esi/character-skills/1/remap-input').status_code,405)

if __name__=='__main__':unittest.main()
