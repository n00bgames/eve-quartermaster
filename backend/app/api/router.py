from app.api.ship_analytics import router as ship_analytics_router
from app.api.integration_keys import router as integration_keys_router
from app.api.integrations import router as integrations_router
from app.api.integration_tools import router as integration_tools_router
from app.api.integration_personal import router as integration_personal_router
from app.api.integration_pi_resources import router as integration_pi_resources_router
from app.api.integration_esi_public import router as integration_esi_public_router
from app.api.eqmbot import router as eqmbot_router
from app.api.eqmbot_interactions import router as eqmbot_interactions_router
from app.api.ship_reports import router as ship_reports_router
from app.api.ships import router as ships_router
from app.api.shared_inventory import router as shared_inventory_router
from app.api.account_sso import router as account_sso_router
from app.api.asset_downloads import router as asset_downloads_router
from app.api.password_recovery import router as password_recovery_router
from app.api.inventory_reports import router as inventory_reports_router
from app.api.industry_reports import router as industry_reports_router
from app.api.dscan import router as dscan_router
from app.api.local_scan import router as local_scan_router
from app.api.intel import router as intel_router
from app.api.intel_reports import router as intel_reports_router, public_router as public_intel_reports_router
from app.api.fleet_assignments import router as fleet_assignments_router
from fastapi import APIRouter
from app.api.mission_atlas import router as mission_atlas_router
from app.api.pi_planner import router as pi_planner_router

from app.api.analytics import router as analytics_router
from app.api.auth import router as auth_router
from app.api.bounty_analytics import router as bounty_analytics_router
from app.api.battle_reports import router as battle_reports_router
from app.api.characters import router as characters_router
from app.api.contracts import router as contracts_router
from app.api.corporate_exchange import router as corporate_exchange_router
from app.api.corporate_exchange_bids import router as corporate_exchange_bids_router
from app.api.database_admin import router as database_admin_router
from app.api.context import router as context_router
from app.api.corporations import router as corporations_router
from app.api.esi import router as esi_router
from app.api.attribute_remap import router as attribute_remap_router
from app.api.events import router as events_router
from app.api.financial_analytics import router as financial_analytics_router
from app.api.character_standings import router as character_standings_router
from app.api.fittings import router as fittings_router
from app.api.health import router as health_router
from app.api.hypernet import router as hypernet_router
from app.api.hypernet_analytics import router as hypernet_analytics_router
from app.api.jump_clones import router as jump_clones_router
from app.api.killboard import router as killboard_router
from app.api.mail import router as mail_router
from app.api.market import router as market_router
from app.api.plex import router as plex_router
from app.api.manufacturing import router as manufacturing_router
from app.api.ship_orders import router as ship_orders_router
from app.api.mining_ledger import router as mining_ledger_router
from app.api.mining_settlements import router as mining_settlements_router
from app.api.metadata import router as metadata_router
from app.api.navigation import router as navigation_router
from app.api.notifications import router as notifications_router
from app.api.notes import router as notes_router
from app.api.planetary_industry import router as planetary_industry_router
from app.api.planetary_analytics import router as planetary_analytics_router
from app.api.pi_resources import router as pi_resources_router
from app.api.quartermaster import router as quartermaster_router
from app.api.research_projects import router as research_projects_router
from app.api.recruiting import router as recruiting_router
from app.api.sde import router as sde_router
from app.api.doctrines import router as doctrines_router
from app.api.skill_plans import router as skill_plans_router
from app.api.srp import router as srp_router

from app.api.quartermaster_oversight import router as quartermaster_oversight_router

from app.api.client_links import router as client_links_router

api_router = APIRouter()
api_router.include_router(intel_reports_router)
api_router.include_router(public_intel_reports_router)
api_router.include_router(integration_keys_router)
api_router.include_router(integrations_router)
api_router.include_router(integration_tools_router)
api_router.include_router(integration_personal_router)
api_router.include_router(integration_pi_resources_router)
api_router.include_router(integration_esi_public_router)
api_router.include_router(eqmbot_router)
api_router.include_router(eqmbot_interactions_router)
api_router.include_router(client_links_router)
api_router.include_router(account_sso_router)
api_router.include_router(ship_reports_router)
api_router.include_router(ships_router)
api_router.include_router(shared_inventory_router)
api_router.include_router(ship_analytics_router)
api_router.include_router(industry_reports_router)
api_router.include_router(inventory_reports_router)
api_router.include_router(local_scan_router)
api_router.include_router(dscan_router)
api_router.include_router(quartermaster_oversight_router)
api_router.include_router(mission_atlas_router)
api_router.include_router(pi_planner_router)
api_router.include_router(analytics_router)
api_router.include_router(asset_downloads_router)
api_router.include_router(auth_router)
api_router.include_router(password_recovery_router)
api_router.include_router(bounty_analytics_router)
api_router.include_router(battle_reports_router)
api_router.include_router(characters_router)
api_router.include_router(corporations_router)
api_router.include_router(contracts_router)
api_router.include_router(corporate_exchange_router)
api_router.include_router(corporate_exchange_bids_router)
api_router.include_router(database_admin_router)
api_router.include_router(context_router)
api_router.include_router(events_router)
api_router.include_router(financial_analytics_router)
api_router.include_router(fittings_router)
api_router.include_router(health_router)
api_router.include_router(hypernet_router)
api_router.include_router(hypernet_analytics_router)
api_router.include_router(jump_clones_router)
api_router.include_router(killboard_router)
api_router.include_router(mail_router)
api_router.include_router(market_router)
api_router.include_router(plex_router)
api_router.include_router(manufacturing_router)
api_router.include_router(ship_orders_router)
api_router.include_router(mining_ledger_router)
api_router.include_router(mining_settlements_router)
api_router.include_router(metadata_router)
api_router.include_router(navigation_router)
api_router.include_router(notifications_router)
from app.api.notification_delivery import router as notification_delivery_router
api_router.include_router(notification_delivery_router)
api_router.include_router(notes_router)
api_router.include_router(planetary_industry_router)
api_router.include_router(planetary_analytics_router)
api_router.include_router(pi_resources_router)
api_router.include_router(quartermaster_router)
api_router.include_router(research_projects_router)
api_router.include_router(recruiting_router)
api_router.include_router(sde_router)
api_router.include_router(esi_router)
api_router.include_router(attribute_remap_router)
api_router.include_router(character_standings_router)
api_router.include_router(doctrines_router)
api_router.include_router(skill_plans_router)
api_router.include_router(srp_router)

api_router.include_router(fleet_assignments_router)

api_router.include_router(intel_router)

from app.api.appearance import router as appearance_router
api_router.include_router(appearance_router)

from app.api.journey import router as journey_router
api_router.include_router(journey_router)

from app.api.matchups import router as matchups_router
api_router.include_router(matchups_router)

from app.api.intel_membership import router as intel_membership_router
api_router.include_router(intel_membership_router)

from app.api.intel_alliance import router as intel_alliance_router
api_router.include_router(intel_alliance_router)

from app.api.receipts import router as receipts_router
api_router.include_router(receipts_router)

from app.api.character_notes import router as character_notes_router
api_router.include_router(character_notes_router)

from app.api.structures import router as structures_router
api_router.include_router(structures_router)

from app.api.app_update import router as app_update_router
api_router.include_router(app_update_router)
from app.api.structure_timers import router as structure_timers_router
api_router.include_router(structure_timers_router)

from app.api.journey_insights import router as journey_insights_router, public_router as journey_views_router
api_router.include_router(journey_insights_router)
api_router.include_router(journey_views_router)

from app.api.moon_schedules import router as moon_schedules_router
api_router.include_router(moon_schedules_router)

from app.api.calendar_import import router as calendar_import_router
api_router.include_router(calendar_import_router)

from app.api.skill_point_history import router as skill_point_history_router
api_router.include_router(skill_point_history_router)

from app.api.market_orders import router as market_orders_router
api_router.include_router(market_orders_router)

from app.api.commander import router as commander_router
api_router.include_router(commander_router)
from app.api.dashboard import router as dashboard_router
api_router.include_router(dashboard_router)
