import asyncio
import time
from collections import OrderedDict

from fastapi import HTTPException

SCRIPT = """local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],61) end; return n"""


class RateLimiter:
    def __init__(self, limit):
        self.limit = limit
        self.local = OrderedDict()
        self.lock = asyncio.Lock()

    async def check(self, redis, user_id, endpoint):
        now = time.time()
        window = int(now // 60)
        key = f"ai-limit:{endpoint}:{user_id}:{window}"
        mode = "redis"
        try:
            count = int(await redis.eval(SCRIPT, 1, key))
        except Exception:
            mode = "local_fallback"
            # Bounded per-process protection when the distributed limiter is down.
            async with self.lock:
                while self.local and (next(iter(self.local.values()))[1] < now or len(self.local) >= 10000):
                    self.local.popitem(last=False)
                previous, _ = self.local.get(key, (0, (window + 1) * 60))
                count = previous + 1
                self.local[key] = (count, (window + 1) * 60)
        if count > self.limit:
            raise HTTPException(429, "Please wait before making another request", headers={"Retry-After": str(max(1, int((window + 1) * 60 - now)))})
        return mode
