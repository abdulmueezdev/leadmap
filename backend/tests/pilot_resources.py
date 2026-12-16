"""Sample an isolated pilot. Only sums and counts leave the disposable runtime."""
from __future__ import annotations

import asyncio
import os
import subprocess
import time
from pathlib import Path

from redis.asyncio import Redis
from sqlalchemy import text

from app.core.database import AsyncSessionLocal
from app.services.website_intelligence.queue import RESERVATION_KEY
from pilot_evidence import require


def process_sample(worker, api, descendants):
    output = subprocess.check_output(
        ["ps", "-axo", "pid=,ppid=,rss=,%cpu="], text=True, timeout=5, env={"LC_ALL":"C", "PATH":os.defpath},
    )
    table = {}
    for line in output.splitlines():
        pid, parent, rss, cpu = line.split()
        table[int(pid)] = (int(parent), int(rss), float(cpu))
    tree = {worker}
    while True:
        nested = {pid for pid, stat in table.items() if stat[0] in tree} - tree
        if not nested:
            break
        tree.update(nested)
    require(worker in table and api in table, "pilot_service_exited")
    descendants.update(tree - {worker})
    temporary_bytes = 0
    temp = Path(os.environ["TMPDIR"])
    for path in temp.rglob("*"):
        try:
            if path.is_file():
                temporary_bytes += path.stat().st_size
        except FileNotFoundError:
            pass
    return {
        "worker_rss_kib": table[worker][1], "api_rss_kib": table[api][1],
        "worker_tree_rss_kib": sum(table[pid][1] for pid in tree),
        "query_children_rss_kib": sum(table[pid][1] for pid in tree if pid != worker),
        "worker_tree_cpu_percent": round(sum(table[pid][2] for pid in tree), 2),
        "api_cpu_percent": table[api][2], "worker_children": len(tree) - 1,
        "observed_children_alive": len(descendants & table.keys()), "task_tmp_bytes": temporary_bytes,
        "query_directories": len(list(temp.glob("leadmap-overture-*"))),
    }


class PilotResources:
    interval = 0.25

    def __init__(self, worker, api, user):
        self.worker, self.api, self.user = worker, api, user
        self.samples, self.descendants = [], set()
        self.stop = asyncio.Event()

    async def sample(self):
        stats = await asyncio.to_thread(process_sample, self.worker, self.api, self.descendants)
        async with AsyncSessionLocal() as db:
            db.info["rls_user_id"] = str(self.user)
            counts = (await db.execute(text("""
                SELECT (SELECT count(*) FROM website_audits WHERE status='running'),
                       (SELECT count(*) FROM website_audits WHERE status='pending'),
                       (SELECT count(*) FROM search_sessions WHERE status IN ('gathering','enriching','scoring')),
                       (SELECT count(*) FROM search_sessions WHERE status='pending')
            """))).one()
        pipe = self.redis.pipeline(transaction=False)
        scan_depth, audit_depth, reservations, unacked = await (
            pipe.llen("celery").llen("website_audits").zcard(RESERVATION_KEY).hlen("unacked").execute()
        )
        memory = await self.redis.info("memory")
        stats.update(
            active_audits=counts[0], pending_audits=counts[1], active_scans=counts[2], pending_scans=counts[3],
            active_tasks=counts[0] + counts[2], queue_depth=scan_depth + audit_depth,
            reservations=reservations, unacked=unacked, redis_used_bytes=memory["used_memory"],
        )
        self.samples.append(stats)
        return stats

    async def _observe(self):
        while not self.stop.is_set():
            try:
                await asyncio.wait_for(self.stop.wait(), self.interval)
            except asyncio.TimeoutError:
                await self.sample()

    async def __aenter__(self):
        self.redis = Redis.from_url(os.environ["REDIS_URL"], socket_timeout=3)
        await self.sample()
        self.start = time.monotonic()
        self.sampler = asyncio.create_task(self._observe())
        return self

    async def __aexit__(self, typ, value, tb):
        self.seconds = round(time.monotonic() - self.start, 3)
        self.stop.set()
        try:
            await self.sampler
            checks = ("active_tasks", "pending_audits", "pending_scans", "queue_depth", "reservations",
                      "unacked", "worker_children", "observed_children_alive", "query_directories")
            for _ in range(20):
                last = await self.sample()
                self.drained = {key:last[key] for key in checks}
                if not any(self.drained.values()):
                    break
                await asyncio.sleep(self.interval)
        finally:
            await self.redis.aclose()

    def report(self):
        return {
            "interval_after_sample_seconds":self.interval, "samples":len(self.samples),
            "task_window_seconds":self.seconds, "concurrency_limit":2,
            "worker_child_processes_seen":len(self.descendants),
            "before":self.samples[0],
            "peaks":{key:max(row[key] for row in self.samples) for key in self.samples[0]},
            "after":self.samples[-1], "cleanup_checks":self.drained,
            "total_network_transfer_bytes":None,
        }
