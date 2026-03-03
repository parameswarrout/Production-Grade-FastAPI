from slowapi import Limiter
from slowapi.util import get_remote_address

# Create a rate limiter instance that uses the client's IP address.
# The default limit is applied if a route uses @limiter.limit configured for it.
limiter = Limiter(key_func=get_remote_address, default_limits=["100/minute"])
