import unittest

from levelup.core.access.policy import (
    Action, Grant, Membership, Module, Principal, Resource, ResourceKind, Role, allowed,
)


class AccessPolicyTest(unittest.TestCase):
    def test_admin_is_isolated_by_tenant_even_with_same_agency(self):
        actor = Principal('alex', memberships=(Membership('t1', Role.ADMIN),))
        self.assertTrue(allowed(actor, Action.MANAGE, Resource(Module.CRM, 't1', 'a1')))
        self.assertFalse(allowed(actor, Action.READ, Resource(Module.CRM, 't2', 'a1')))

    def test_platform_identity_is_not_a_tenant_membership(self):
        actor = Principal('platform', platform_admin=True)
        self.assertTrue(allowed(actor, Action.MANAGE, Resource(Module.ADMINISTRATION)))
        self.assertFalse(allowed(actor, Action.READ, Resource(Module.CONVERSATIONS, 't1')))

    def test_agency_privilege_is_limited_to_managed_agency(self):
        actor = Principal('agency', managed_agencies=frozenset({'a1'}))
        self.assertTrue(allowed(actor, Action.MANAGE, Resource(Module.AGENCY, agency_id='a1')))
        self.assertFalse(allowed(actor, Action.READ, Resource(Module.AGENCY, agency_id='a2')))
        self.assertFalse(allowed(actor, Action.WRITE, Resource(Module.CRM, 't1', 'a1')))

    def test_grant_is_bound_to_action_and_specific_pipeline(self):
        grants = frozenset({Grant(Module.SALES, Action.WRITE, ResourceKind.PIPELINE, 'p1')})
        actor = Principal('seller', memberships=(Membership('t1', Role.SELLER, grants),))
        pipeline = Resource(Module.SALES, 't1', kind=ResourceKind.PIPELINE, resource_id='p1')
        self.assertTrue(allowed(actor, Action.WRITE, pipeline))
        self.assertFalse(allowed(actor, Action.READ, pipeline))
        self.assertFalse(allowed(actor, Action.WRITE, Resource(Module.SALES, 't1')))
        self.assertFalse(allowed(actor, Action.WRITE, Resource(Module.SALES, 't1', kind=ResourceKind.PIPELINE, resource_id='p2')))

    def test_scope_disagreement_fails_even_for_admin(self):
        actor = Principal('admin', memberships=(Membership('t1', Role.ADMIN),))
        resource = Resource(Module.CRM, 't1', kind=ResourceKind.CALENDAR, resource_id='c1')
        self.assertFalse(allowed(actor, Action.READ, resource))

    def test_manage_cannot_be_assigned_to_non_admin(self):
        grants = frozenset({Grant(Module.ADMINISTRATION, Action.MANAGE)})
        actor = Principal('manager', memberships=(Membership('t1', Role.MANAGER, grants),))
        self.assertFalse(allowed(actor, Action.MANAGE, Resource(Module.ADMINISTRATION, 't1')))

    def test_inactive_identity_and_ambiguous_membership_are_denied(self):
        membership = Membership('t1', Role.ADMIN)
        target = Resource(Module.CRM, 't1')
        self.assertFalse(allowed(Principal('a', active=False, memberships=(membership,)), Action.READ, target))
        self.assertFalse(allowed(Principal('b', memberships=(membership, membership)), Action.READ, target))


if __name__ == '__main__':
    unittest.main()
