import json
from hashlib import sha256

# Redis time governs admission, fencing and lifecycle timestamps on every worker.
# At most two active scores need checking. Result keys outlive the longest run.
ACTIVE = "runs:active"
LEASE_MS = 8000
RETENTION = 900
PRELUDE = """
local clock = redis.call('TIME')
local now = clock[1] * 1000 + math.floor(clock[2] / 1000)
local active = KEYS[1]
local id = ARGV[1]
local meta = 'runs:' .. id
local rows = meta .. ':rows'
local function finish(target, status, reason)
    local key = 'runs:' .. target
    if redis.call('EXISTS', key) == 1 then
        redis.call('HSET', key, 'status', status, 'reason', reason, 'ended', now)
        redis.call('HDEL', key, 'secret')
    end
    redis.call('ZREM', active, target)
end
for _, stale in ipairs(redis.call('ZRANGEBYSCORE', active, '-inf', now)) do
    finish(stale, 'failed', 'Run owner stopped or exceeded deadline')
end
"""
ADMIT = """
if redis.call('HGET', meta, 'secret') == ARGV[3] then return 0 end
local cooldown = redis.call('PTTL', KEYS[2])
if cooldown > 0 then return cooldown end
if redis.call('ZCARD', active) >= 2 then return 1000 end
redis.call('SET', KEYS[2], 1, 'PX', 1000)
redis.call('HSET', meta, 'config', ARGV[2], 'secret', ARGV[3], 'status', 'queued',
           'created', now, 'deadline', now + tonumber(ARGV[4]), 'scenario', ARGV[5])
redis.call('EXPIRE', meta, ARGV[6])
redis.call('ZADD', active, now + tonumber(ARGV[7]), id)
return 0
"""
OWNED = """
if redis.call('HGET', meta, 'secret') ~= ARGV[2] then return 0 end
"""
RENEW = """
local deadline = tonumber(redis.call('HGET', meta, 'deadline'))
redis.call('ZADD', active, math.min(deadline, now + tonumber(ARGV[3])), id)
if redis.call('HGET', meta, 'status') == 'queued' then
    redis.call('HSET', meta, 'status', 'running', 'started', now)
end
return 1
"""
BEGIN_ATTEMPT = """
if redis.call('HSETNX', meta .. ':attempts', ARGV[3], 'started') == 1 then
    redis.call('HINCRBY', meta, 'attempted', 1)
    redis.call('PEXPIREAT', meta .. ':attempts', redis.call('PEXPIRETIME', meta))
end
return 1
"""
APPEND = """
if redis.call('HGET', meta .. ':attempts', ARGV[3]) == 'started' then
    redis.call('HSET', meta .. ':attempts', ARGV[3], 'recorded')
    redis.call('RPUSH', rows, ARGV[4])
    redis.call('PEXPIREAT', rows, redis.call('PEXPIRETIME', meta))
end
return 1
"""
CANCEL = """
if redis.call('EXISTS', meta) == 0 then return 0 end
if redis.call('ZSCORE', active, id) then finish(id, 'cancelled', 'Cancelled by caller') end
return 1
"""


class RunStore:
    def __init__(self, redis):
        self.redis = redis
        def script(source):
            return redis.register_script(PRELUDE + source)
        self._admit = script(ADMIT)
        self._renew = script(OWNED + RENEW)
        self._begin = script(OWNED + BEGIN_ATTEMPT)
        self._append = script(OWNED + APPEND)
        self._finish = script(OWNED + "finish(id, ARGV[3], ARGV[4]) return 1")
        self._cancel = script(CANCEL)
        self._snapshot = script("""
local metadata = redis.call('HGETALL', meta)
return {metadata, redis.call('LRANGE', rows, ARGV[2], ARGV[3]), now}
""")

    async def admit(self, run, config, secret, deadline, scenario, peer):
        cooldown = "runs:cooldown:" + sha256(peer.encode()).hexdigest()
        return await self._admit(keys=[ACTIVE, cooldown], args=[
            run, config.model_dump_json(), secret, deadline * 1000, scenario, RETENTION, LEASE_MS])

    async def renew(self, run, secret):
        return await self._renew(keys=[ACTIVE], args=[run, secret, LEASE_MS])

    async def begin_attempt(self, run, secret, request_id):
        return await self._begin(keys=[ACTIVE], args=[run, secret, request_id])

    async def append(self, run, secret, row):
        return await self._append(keys=[ACTIVE], args=[run, secret, row["request_id"], json.dumps(row)])

    async def finish(self, run, secret, status, reason=""):
        return await self._finish(keys=[ACTIVE], args=[run, secret, status, reason])

    async def cancel(self, run):
        return await self._cancel(keys=[ACTIVE], args=[run])

    async def snapshot(self, run, start=0, end=-1):
        fields, rows, now = await self._snapshot(keys=[ACTIVE], args=[run, start, end])
        meta = {k.decode(): v.decode() for k, v in zip(fields[::2], fields[1::2])}
        return meta, [json.loads(row) for row in rows], now
