from faststream.redis import RedisBroker

from app.core.config import get_settings

broker = RedisBroker(get_settings().redis_url)
