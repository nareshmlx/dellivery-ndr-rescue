"""Background work: polling the TMS for new NDRs, and the reminder timer.

Both run as threads inside the web process. Polling is the source of truth,
because the TMS engineer said the webhook drops events. The webhook endpoint
only wakes the poller early; we never trust what the webhook body says.
"""

from __future__ import annotations

import datetime as dt
import logging
import math
import threading
import time
import traceback

from app.agent import tenant_of

log = logging.getLogger("loops")

PER_PAGE = 50
FRESH_SECONDS = 2 * 3600  # newer than this is always contacted, whatever the backlog limit says
MIN_GAP_SECONDS = 20      # webhooks can wake the poller, but not more often than this


class Poller:
    """Reads the NDR feed page by page and starts a conversation for each new NDR.

    The page we got to is saved in the kv table, so a restart carries on from there.
    New NDRs are added at the END of the feed, so every cycle also reads the last
    page: otherwise a new one would wait for the sweep to get through 40 pages.
    """

    def __init__(self, agent, store, config):
        self.agent, self.store, self.config = agent, store, config
        self.wake = threading.Event()

    def poll_once(self) -> int:
        config, store = self.config, self.store
        client, tenant = self.agent.client_for(config.tms_api_key), tenant_of(config.tms_api_key)
        cursor = f"poll_page:{tenant}"
        self.room = config.poll_max_new_per_cycle  # how many more conversations this cycle may start
        page = int(store.get_kv(cursor, "1"))
        data = client.get_ndr_page(page)
        last_page = max(1, math.ceil(data["total"] / PER_PAGE))
        if last_page != page:
            self._start_new(client.get_ndr_page(last_page)["data"], tenant)
        for turn in range(config.poll_pages_per_cycle):
            if turn:
                data = client.get_ndr_page(page)
            if not self._start_new(data["data"], tenant):
                break  # cycle is full: stay on this page, so nothing is skipped
            page = data["next_page"] or 1
            store.set_kv(cursor, page)
            if page == 1:
                break  # reached the end: start again next cycle
        store.set_kv("last_poll_at", time.time())
        return config.poll_max_new_per_cycle - self.room

    def _start_new(self, ndrs: list, tenant: str) -> bool:
        """Start conversations for NDRs we haven't seen. False if there was no room for all of them."""
        started = self.store.one("SELECT COUNT(*) AS n FROM conversations WHERE tenant = ?", [tenant])["n"]
        for ndr in reversed(ndrs):  # newest first
            if self.store.latest_for_ndr(tenant, ndr["ndr_id"]):
                continue
            attempted = dt.datetime.fromisoformat(ndr["attempted_at"].replace("Z", "+00:00")).timestamp()
            if self.agent.clock() - attempted > FRESH_SECONDS and started >= self.config.poll_backlog_limit:
                continue  # old backlog: the pilot limit is reached
            if self.room <= 0:
                return False
            self.agent.start(ndr, self.config.tms_api_key)
            self.room -= 1
            started += 1
        return True

    def run(self) -> None:
        while True:
            try:
                started = self.poll_once()
                log.info("poll done: %d new conversations, next page %s", started,
                         self.store.get_kv(f"poll_page:{tenant_of(self.config.tms_api_key)}", "1"))
            except Exception:  # the TMS being down must not kill the loop
                log.warning("poll failed: %s", traceback.format_exc(limit=1))
            self.wake.clear()
            time.sleep(MIN_GAP_SECONDS)
            self.wake.wait(max(0, self.config.poll_interval_seconds - MIN_GAP_SECONDS))


def reminder_loop(agent, every_seconds: float = 10) -> None:
    """Send due reminders, hand silent chats to the desk, and finish interrupted writes."""
    rounds = 0
    while True:
        try:
            agent.tick()
            if rounds % 30 == 0:  # at startup, then every 5 minutes
                agent.finish_interrupted_writes()
        except Exception:
            log.warning("reminder loop: %s", traceback.format_exc(limit=1))
        rounds += 1
        time.sleep(every_seconds)


def start_background(agent, poller, config) -> None:
    log.info("reminder loop on: remind after %g min, desk after %g more", config.reminder_after_minutes, config.handoff_after_minutes)
    threading.Thread(target=reminder_loop, args=(agent,), daemon=True, name="reminders").start()
    if config.tms_api_key:
        log.info("poller on: every %g seconds", config.poll_interval_seconds)
        threading.Thread(target=poller.run, daemon=True, name="poller").start()
    else:
        log.info("TMS_API_KEY is not set: poller is off")
