from fastapi import APIRouter, Depends, HTTPException
from typing import List, Dict, Any
from agentic_core.auth.core import get_current_user
from agentic_core.commercial.partnership_framework import PartnershipFramework, PartnershipTier

router = APIRouter(prefix="/partnerships", tags=["Diplomatic Corps"])
framework = PartnershipFramework()
#  W2703 (F07; FU-2209) - THE APPLICATIONS, in this process's memory (a restart empties it), each carrying its maker: the
#  signed-in account's id (MAKER; none with sign-in off). This is the framework's own partners, so every reader of it
#  reads the one store, which agentic_core/retention.py's process-memory list names (per account). The status read
#  answers another account's application exactly as an id that names none (404, the same words); an administrator
#  reads every one; the maker is never shown in an answer.
_APPLICATIONS: dict = {}
framework.partners = _APPLICATIONS
MAKER = "maker_account_id"
NOT_FOUND = "Partner not found"


def _shown(rec: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in rec.items() if k != MAKER}

@router.get("/registry")
async def get_partnership_registry():
    """ARTICLE 755: Public Partnership Registry."""
    return framework.get_public_registry()

@router.post("/onboard")
async def onboard_partner(entity_name: str, tier: int, user: dict | None = Depends(get_current_user)):
    """
    Tier mapping: 1=Associate, 2=Certified, 3=Strategic
    """
    if tier == 1:
        ptier = PartnershipTier.TIER_1
    elif tier == 2:
        ptier = PartnershipTier.TIER_2
    elif tier == 3:
        ptier = PartnershipTier.TIER_3
    else:
        raise HTTPException(status_code=400, detail="Invalid partnership tier")

    from agentic_core.auth import owner_ids as _oi2703
    made = framework.initiate_onboarding(entity_name, ptier)
    made[MAKER] = _oi2703.maker_of(user if isinstance(user, dict) else None)     # W2703 - its maker, by account id
    return _shown(made)

@router.get("/status/{partner_id}")
async def get_partner_status(partner_id: str, user: dict | None = Depends(get_current_user)):
    #  W2703 (FU-2209) - another account's application is answered exactly as an id that names none
    from agentic_core.auth import owner_ids as _oi2703
    rec = framework.partners.get(partner_id)
    if isinstance(rec, dict) and _oi2703.may_record(user if isinstance(user, dict) else None, rec.get(MAKER)):
        return _shown(rec)
    raise HTTPException(status_code=404, detail=NOT_FOUND)
