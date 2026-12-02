-- Credit uses millionths of a token. One elapsed ms earns rate units.
local key = KEYS[1]
local unit = 1000000
local capacity = tonumber(ARGV[1]) * unit
local rate = tonumber(ARGV[2])
local stored = redis.call('HMGET', key, 'credit', 'updated')
local credit = capacity
local updated = now
if stored[1] then
    updated = math.max(now, tonumber(stored[2]))
    local elapsed = math.min(updated - tonumber(stored[2]), math.ceil(capacity / rate))
    credit = math.min(capacity, tonumber(stored[1]) + elapsed * rate)
end
local allowed = 0
if credit >= unit then
    credit = credit - unit
    allowed = 1
end
redis.call('HSET', key, 'credit', credit, 'updated', updated)
redis.call('PEXPIREAT', key, updated + math.ceil((capacity - credit) / rate))
local next_token = updated + math.ceil((unit - credit % unit) / rate)
return {allowed, math.floor(credit / unit), next_token, now}
