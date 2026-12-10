---
Status: open
Labels: wayfinder:grilling
Assignee:
Blocked-by:
---
# Auth approach for the API skeleton: single-user vs multi-tenant

## Question

For the first shippable skeleton, what is the auth model — a single-operator account
(one org, one admin user, simple token/key auth) or a multi-tenant design (orgs as
tenants from day one)? The skeleton needs *something* shippable at the milestone; the
choice also shapes the later-phase fog (web dashboard, email/Slack delivery, multi-org
support) recorded on the map. Decide now what the skeleton ships with, and state
explicitly what the later phases would have to change if multi-org arrives — the goal is
a decision, not a migration plan.
