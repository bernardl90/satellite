import os
import joblib
import functools
import hashlib
import json
from typing import Callable, Any

def disk_cache(cache_dir: str, aoi_name: str, aoi_geom: Any):
    """
    Decorator to cache the result of a function to disk.
    The cache key is generated from the function name, its arguments, and the AOI.

    Args:
        cache_dir: The directory where the cache files will be stored.
        aoi_name: A unique name for the area of interest.
        aoi_geom: The geometry of the area of interest.
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            if not os.path.exists(cache_dir):
                os.makedirs(cache_dir)

            # Generate a stable hash for the AOI geometry
            aoi_hash = hashlib.md5(json.dumps(aoi_geom, sort_keys=True).encode()).hexdigest()[:8]

            # Generate cache key from function name, args, kwargs, and AOI hash
            arg_str = str(args) + str(kwargs)
            arg_hash = hashlib.md5(arg_str.encode()).hexdigest()
            cache_key = f"{func.__name__}_{aoi_name}_{aoi_hash}_{arg_hash}.pkl"
            cache_path = os.path.join(cache_dir, cache_key)

            if os.path.exists(cache_path):
                print(f"Loading cached result for {func.__name__} from {cache_path}")
                return joblib.load(cache_path)
            else:
                result = func(*args, **kwargs)
                print(f"Saving result for {func.__name__} to {cache_path}")
                joblib.dump(result, cache_path)
                return result
        return wrapper
    return decorator
