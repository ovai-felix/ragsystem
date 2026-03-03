"""Campaign router — REST endpoints for outbound campaign management."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from rag.auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/agent/campaigns", tags=["campaigns"])

# Module-level campaign manager (initialized in server lifespan)
_campaign_manager = None


def get_campaign_manager():
    global _campaign_manager
    if _campaign_manager is None:
        from rag.agents.campaign import CampaignManager
        _campaign_manager = CampaignManager()
    return _campaign_manager


# --- Request/Response models ---


class CampaignCreateRequest(BaseModel):
    name: str
    description: str = ""
    contact_ids: list[str] = Field(default_factory=list)
    script_template: str = ""
    collection_name: str = ""
    vertical: str = "autotrader"


class CampaignResponse(BaseModel):
    campaign_id: str
    name: str
    description: str = ""
    status: str
    contact_ids: list[str] = Field(default_factory=list)
    completed_count: int = 0
    total_count: int = 0
    results: list[dict] = Field(default_factory=list)
    created_at: str = ""


# --- Endpoints ---


@router.post("", response_model=CampaignResponse)
async def create_campaign(
    req: CampaignCreateRequest,
    current_user: str = Depends(get_current_user),
):
    """Create a new outbound campaign."""
    mgr = get_campaign_manager()
    campaign = mgr.create(
        name=req.name,
        description=req.description,
        contact_ids=req.contact_ids,
        script_template=req.script_template,
        collection_name=req.collection_name,
    )
    return mgr.to_dict(campaign)


@router.get("", response_model=list[CampaignResponse])
async def list_campaigns(
    current_user: str = Depends(get_current_user),
):
    """List all campaigns."""
    mgr = get_campaign_manager()
    return [mgr.to_dict(c) for c in mgr.list_campaigns()]


@router.get("/{campaign_id}", response_model=CampaignResponse)
async def get_campaign(
    campaign_id: str,
    current_user: str = Depends(get_current_user),
):
    """Get campaign details."""
    mgr = get_campaign_manager()
    campaign = mgr.get(campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return mgr.to_dict(campaign)


@router.post("/{campaign_id}/start", response_model=CampaignResponse)
async def start_campaign(
    campaign_id: str,
    current_user: str = Depends(get_current_user),
):
    """Start or resume a campaign."""
    mgr = get_campaign_manager()
    campaign = await mgr.start(campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return mgr.to_dict(campaign)


@router.post("/{campaign_id}/pause", response_model=CampaignResponse)
async def pause_campaign(
    campaign_id: str,
    current_user: str = Depends(get_current_user),
):
    """Pause a running campaign."""
    mgr = get_campaign_manager()
    campaign = await mgr.pause(campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return mgr.to_dict(campaign)


@router.post("/{campaign_id}/cancel", response_model=CampaignResponse)
async def cancel_campaign(
    campaign_id: str,
    current_user: str = Depends(get_current_user),
):
    """Cancel a campaign."""
    mgr = get_campaign_manager()
    campaign = await mgr.cancel(campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return mgr.to_dict(campaign)


class CallResultResponse(BaseModel):
    contact_id: str = ""
    call_id: str = ""
    status: str = ""
    duration_seconds: float = 0.0
    summary: str = ""
    next_action: str = ""
    crm_updated: bool = False
    timestamp: str = ""


@router.get("/{campaign_id}/calls", response_model=list[CallResultResponse])
async def get_campaign_calls(
    campaign_id: str,
    current_user: str = Depends(get_current_user),
):
    """Get call results for a campaign."""
    mgr = get_campaign_manager()
    campaign = mgr.get(campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    from dataclasses import asdict
    return [asdict(r) for r in campaign.results]
