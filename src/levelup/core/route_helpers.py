from functools import wraps
from flask import abort, g

from .access.policy import Action, Module, Resource, allowed


def require_module(module: Module, action: Action = Action.READ, tenant_scoped: bool = True):
    def decorator(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if not getattr(g, 'actor', None):
                abort(403)
            res = Resource(
                module=module,
                tenant_id=g.tenant if tenant_scoped else None,
                agency_id=g.agency_id if not tenant_scoped and module is Module.AGENCY else None,
            )
            if not allowed(g.actor, action, res):
                abort(403)
            return fn(*args, **kwargs)
        return wrapped
    return decorator


def can_module(module: Module, action: Action = Action.READ, tenant_scoped: bool = True) -> bool:
    if not getattr(g, 'actor', None):
        return False
    res = Resource(
        module=module,
        tenant_id=g.tenant if tenant_scoped else None,
        agency_id=g.agency_id if not tenant_scoped and module is Module.AGENCY else None,
    )
    return allowed(g.actor, action, res)
