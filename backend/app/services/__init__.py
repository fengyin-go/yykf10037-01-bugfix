"""领域服务注册表：通用资源路由按模块 key 分派到独立业务服务。"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.disaster_event import DisasterEventService
from app.services.team_deploy import TeamDeployService
from app.services.material_alloc import MaterialAllocService
from app.services.search_rescue import SearchRescueService
from app.services.supply_station import SupplyStationService
from app.services.first_aid import FirstAidService
from app.services.comm_tower import CommTowerService
from app.services.affiliate import AffiliateService
from app.services.damage import DamageService
from app.services.restore import RestoreService
from app.services.volunteer import VolunteerService
from app.services.warning import WarningService
from app.services.patrol import PatrolService
from app.services.donation import DonationService
from app.services.shelter import ShelterService
from app.services.transport import TransportService
from app.services.aftermath import AftermathService
from app.services.training import TrainingService
from app.services.tech_support import TechSupportService
from app.services.liaison import LiaisonService

SERVICES: dict[str, BaseModuleService] = {
    "disaster_event": DisasterEventService(),
    "team_deploy": TeamDeployService(),
    "material_alloc": MaterialAllocService(),
    "search_rescue": SearchRescueService(),
    "supply_station": SupplyStationService(),
    "first_aid": FirstAidService(),
    "comm_tower": CommTowerService(),
    "affiliate": AffiliateService(),
    "damage": DamageService(),
    "restore": RestoreService(),
    "volunteer": VolunteerService(),
    "warning": WarningService(),
    "patrol": PatrolService(),
    "donation": DonationService(),
    "shelter": ShelterService(),
    "transport": TransportService(),
    "aftermath": AftermathService(),
    "training": TrainingService(),
    "tech_support": TechSupportService(),
    "liaison": LiaisonService(),
}


def service_for(module: str) -> BaseModuleService | None:
    return SERVICES.get(module)
