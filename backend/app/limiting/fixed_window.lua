local seconds = math.floor(now / 1000)
local limit = tonumber(ARGV[1])
local duration = tonumber(ARGV[2])
local reset = seconds - seconds % duration + duration
local key = KEYS[1]
local stored = redis.call('HMGET', key, 'reset', 'used')
local used = 0
if tonumber(stored[1]) == reset then
    used = tonumber(stored[2])
end
if used >= limit then
    return {0, 0, reset * 1000, now}
end
redis.call('HSET', key, 'reset', reset, 'used', used + 1)
redis.call('EXPIREAT', key, reset)
return {1, limit - used - 1, reset * 1000, now}
