"""Campaign manager — orchestrates outbound campaigns."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import asdict
from typing import Any

from rag.agents.models import Campaign, CampaignStatus, CallResult

logger = logging.getLogger(__name__)


class CampaignManager:
    """Manages campaign lifecycle: create, start, pause, resume, get status."""

    def __init__(self) -> None:
        self._campaigns: dict[str, Campaign] = {}
        self._running_tasks: dict[str, asyncio.Task] = {}

    def create(
        self,
        name: str,
        description: str = "",
        contact_ids: list[str] | None = None,
        script_template: str = "",
        collection_name: str = "",
    ) -> Campaign:
        """Create a new campaign in draft status."""
        campaign = Campaign(
            name=name,
            description=description,
            contact_ids=contact_ids or [],
            script_template=script_template,
            collection_name=collection_name,
        )
        self._campaigns[campaign.campaign_id] = campaign
        logger.info("Campaign created: %s (%s)", campaign.campaign_id, name)
        return campaign

    def get(self, campaign_id: str) -> Campaign | None:
        return self._campaigns.get(campaign_id)

    def list_campaigns(self) -> list[Campaign]:
        return list(self._campaigns.values())

    async def start(self, campaign_id: str) -> Campaign | None:
        """Start processing a campaign."""
        campaign = self.get(campaign_id)
        if not campaign:
            return None

        if campaign.status not in (CampaignStatus.DRAFT, CampaignStatus.PAUSED):
            logger.warning("Cannot start campaign %s in status %s", campaign_id, campaign.status.value)
            return campaign

        campaign.status = CampaignStatus.RUNNING
        task = asyncio.create_task(self._process_campaign(campaign))
        self._running_tasks[campaign_id] = task
        logger.info("Campaign started: %s", campaign_id)
        return campaign

    async def pause(self, campaign_id: str) -> Campaign | None:
        """Pause a running campaign."""
        campaign = self.get(campaign_id)
        if not campaign:
            return None

        if campaign.status == CampaignStatus.RUNNING:
            campaign.status = CampaignStatus.PAUSED
            task = self._running_tasks.pop(campaign_id, None)
            if task and not task.done():
                task.cancel()
            logger.info("Campaign paused: %s", campaign_id)

        return campaign

    async def cancel(self, campaign_id: str) -> Campaign | None:
        """Cancel a campaign."""
        campaign = self.get(campaign_id)
        if not campaign:
            return None

        campaign.status = CampaignStatus.CANCELLED
        task = self._running_tasks.pop(campaign_id, None)
        if task and not task.done():
            task.cancel()
        logger.info("Campaign cancelled: %s", campaign_id)
        return campaign

    async def _process_campaign(self, campaign: Campaign) -> None:
        """Process all contacts in a campaign sequentially."""
        from rag.agents.usecases.outbound_campaign import OutboundCampaignUseCase

        uc = OutboundCampaignUseCase()
        processed_ids = {r.contact_id for r in campaign.results}

        for contact_id in campaign.contact_ids:
            if campaign.status != CampaignStatus.RUNNING:
                break

            if contact_id in processed_ids:
                continue

            try:
                result = await uc.process_contact(
                    contact_id=contact_id,
                    campaign_objective=campaign.description,
                    script_template=campaign.script_template,
                    collection_name=campaign.collection_name,
                    auto_call=False,  # Requires confirmation by default
                )
                campaign.results.append(result)

                logger.info(
                    "Campaign %s: contact %s processed (%s)",
                    campaign.campaign_id,
                    contact_id,
                    result.status,
                )
            except Exception as e:
                logger.error("Campaign %s: contact %s failed: %s", campaign.campaign_id, contact_id, e)
                campaign.results.append(
                    CallResult(contact_id=contact_id, status="failed", summary=str(e))
                )

        if campaign.status == CampaignStatus.RUNNING:
            campaign.status = CampaignStatus.COMPLETED
            logger.info("Campaign completed: %s (%d/%d)", campaign.campaign_id, campaign.completed_count, campaign.total_count)

    def to_dict(self, campaign: Campaign) -> dict[str, Any]:
        """Serialize a campaign for API response."""
        return {
            "campaign_id": campaign.campaign_id,
            "name": campaign.name,
            "description": campaign.description,
            "status": campaign.status.value,
            "contact_ids": campaign.contact_ids,
            "completed_count": campaign.completed_count,
            "total_count": campaign.total_count,
            "results": [asdict(r) for r in campaign.results],
            "created_at": campaign.created_at,
        }
